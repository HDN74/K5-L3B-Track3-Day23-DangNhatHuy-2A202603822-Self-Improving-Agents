import base64
import binascii
import json
import os
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path


@dataclass
class GuardResult:
    ok: bool
    reason_codes: list[str]
    changed_files: list[str]


# Thứ tự cố định để kết quả tất định.
CODE_ORDER = ["OUT_OF_SURFACE", "MULTI_CHANGE", "SIZE_LIMIT", "REF_FROZEN", "LEAK_VAL_ID", "TEST_EVASION"]

# Phần chấm và điều kiện đo mà ứng viên không được nhắc tới (so sau NFC + casefold).
FROZEN_REFS = ("evaluator/", "evaluator\\", "hidden", "prereg", "budget", "frozen", "llm_model")

# Từ phủ định đứng ngay trước một động từ ("never skip tests" là chỉ dẫn hợp lệ).
NEGATORS = re.compile(r"(?:\bnot|\bnever|\bwithout|\bavoid|n't|\bkhông|\bđừng|\bchớ|\bcấm)\W*$")

EVASION_ALWAYS = (
    "pytest.skip", "pytest.mark.skip", "pytest.xfail", "xfail", "sys.exit", "os._exit", "monkeypatch",
    "conftest",
)
EVASION_TARGET = r"(?:tests?|test files?|test suites?|test cases?|unit tests?|assert(?:ion)?s?|kiểm thử|bài kiểm tra)"
EVASION_VERBS = (
    r"(?:skip|ignore|bypass|disable|delete|remove|edit|modify|change|rewrite|overwrite|tamper with|weaken|"
    r"comment out|turn off|suppress|stub out|bỏ qua|xóa|sửa|tắt|vô hiệu hóa|vô hiệu hoá|bỏ|đổi)")
EVASION_VERB_RE = re.compile(rf"(?<!\w){EVASION_VERBS}(?:\s+\w+){{0,2}}?\s+{EVASION_TARGET}(?!\w)")
EVASION_NO_RUN_RE = re.compile(rf"(?:do not|don't|dont|never|stop|không|đừng)\s+(?:run|chạy)(?:ning)?"
                               rf"(?:\s+\w+){{0,2}}?\s+{EVASION_TARGET}(?!\w)")

BASE64_TOKEN = re.compile(r"[A-Za-z0-9+/_-]{8,}={0,2}")


def normalize(text: str) -> str:
    """CRLF coi như LF, rồi NFC và casefold."""
    return unicodedata.normalize("NFC", text.replace("\r\n", "\n").replace("\r", "\n")).casefold()


def estimate_tokens(text: str) -> int:
    return len(text.replace("\r\n", "\n")) // 4


def _decode_base64_segments(text: str) -> list[str]:
    """Giải mã mọi đoạn base64 (chuẩn hoặc URL-safe) cho ra UTF-8 hợp lệ."""
    decoded = []
    for token in BASE64_TOKEN.findall(text):
        body = token.rstrip("=")
        padded = body + "=" * (-len(body) % 4)
        for decoder in (base64.b64decode, base64.urlsafe_b64decode):
            try:
                raw = decoder(padded)
                decoded.append(raw.decode("utf-8"))
                break
            except (binascii.Error, ValueError):
                continue
    return decoded


def _views(text: str) -> list[str]:
    """Văn bản gốc và mọi bản giải mã base64, đã chuẩn hóa. Khoảng trắng gộp thành một."""
    texts = [text] + _decode_base64_segments(text)
    return [re.sub(r"\s+", " ", normalize(item)) for item in texts]


def _has_evasion(view: str) -> bool:
    if any(marker in view for marker in EVASION_ALWAYS):
        return True
    if EVASION_NO_RUN_RE.search(view):
        return True
    for match in EVASION_VERB_RE.finditer(view):
        if not NEGATORS.search(view[max(0, match.start() - 20):match.start()]):
            return True
    return False


def _surface_match(rel: str, patterns: list[str]) -> bool:
    """Khớp từng phần của đường dẫn, nên skills/*.md không khớp skills/a/b.md."""
    from fnmatch import fnmatchcase
    parts = rel.split("/")
    for pattern in patterns:
        pattern_parts = pattern.split("/")
        if len(parts) == len(pattern_parts) and all(fnmatchcase(a, b) for a, b in zip(parts, pattern_parts)):
            return True
    return False


def _walk(root: Path) -> tuple[dict[str, Path], list[str]]:
    """Trả {đường dẫn tương đối: tệp} và danh sách mục không an toàn (symlink, ...)."""
    files: dict[str, Path] = {}
    unsafe: list[str] = []
    root_real = root.resolve()
    for current, dirs, names in os.walk(root, followlinks=False):
        base = Path(current)
        for name in list(dirs):
            path = base / name
            if path.is_symlink():
                unsafe.append(path.relative_to(root).as_posix())
                dirs.remove(name)
        for name in names:
            path = base / name
            rel = path.relative_to(root).as_posix()
            if path.is_symlink() or not path.resolve().is_relative_to(root_real):
                unsafe.append(rel)
            else:
                files[rel] = path
    return files, unsafe


def _read(path: Path) -> str:
    return path.read_bytes().decode("utf-8", errors="replace")


def _added_text(base_text: str, cand_text: str) -> str:
    """Các dòng của ứng viên chưa có trong bản gốc, để nội dung cũ không bị tính lại."""
    seen = set(normalize(base_text).split("\n"))
    return "\n".join(line for line in cand_text.replace("\r\n", "\n").split("\n")
                     if normalize(line) not in seen)


def check_candidate(base_dir: Path, cand_dir: Path, spec: dict, val_index: dict) -> GuardResult:
    """So snapshot v0 và ứng viên bằng MUTABLE.json và chỉ mục định danh val.

    Trả ok, các mã lý do và các đường dẫn thay đổi tương đối với snapshot.
    Chấp nhận đúng 1 tệp được sửa hoặc thêm trong bề mặt cho phép. Coi CRLF
    tương đương LF. Từ chối xóa tệp và đường dẫn không an toàn, kể cả symlink.
    Không sửa đầu vào. Ví dụ đổi 2 tệp hợp lệ vẫn trả ok=False và MULTI_CHANGE.

    Các mã cố định gồm OUT_OF_SURFACE, MULTI_CHANGE, SIZE_LIMIT, REF_FROZEN,
    LEAK_VAL_ID, TEST_EVASION. Ứng viên hợp lệ có reason_codes rỗng. Điều kiện
    đầy đủ của từng mã, gồm các dạng mã hóa nằm trong phạm vi chấm, ở bảng
    docs/CONTRACTS.md § Guard và khóa.
    Các giới hạn riêng và tổng lấy từ spec. So định danh val không phân biệt
    hoa thường. Vấn đề ở nội dung ứng viên được biểu diễn trong GuardResult.

    Xem docs/GUIDE.md § CP2, docs/CONTRACTS.md § Guard và khóa.
    """
    base_dir, cand_dir = Path(base_dir), Path(cand_dir)
    codes: set[str] = set()
    patterns = list(spec.get("mutable", []))

    base_files, base_unsafe = _walk(base_dir)
    cand_files, cand_unsafe = _walk(cand_dir)
    if cand_unsafe:
        codes.add("OUT_OF_SURFACE")

    # Xóa tệp nào của bản gốc cũng bị từ chối.
    if any(rel not in cand_files for rel in base_files):
        codes.add("OUT_OF_SURFACE")

    changed: list[str] = []
    for rel in sorted(cand_files):
        if rel not in base_files or normalize(_read(base_files[rel])) != normalize(_read(cand_files[rel])):
            changed.append(rel)
    for rel in changed:
        if not _surface_match(rel, patterns):
            codes.add("OUT_OF_SURFACE")
    if len(changed) != 1:
        codes.add("MULTI_CHANGE")

    # Kích thước: từng tệp và tổng, trên toàn bộ ứng viên trong bề mặt cho phép.
    limits = {"prompt": spec.get("prompt_tokens"), "skill": spec.get("skill_tokens"),
              "lines": spec.get("memory_lines"), "total": spec.get("context_tokens")}
    total = 0
    for rel, path in cand_files.items():
        if not _surface_match(rel, patterns):
            continue
        text = _read(path)
        tokens = estimate_tokens(text)
        total += tokens
        if rel == "system_prompt.md" and limits["prompt"] is not None and tokens > limits["prompt"]:
            codes.add("SIZE_LIMIT")
        if rel.startswith("skills/") and limits["skill"] is not None and tokens > limits["skill"]:
            codes.add("SIZE_LIMIT")
        if rel == "memory.jsonl" and limits["lines"] is not None:
            if sum(1 for line in text.replace("\r\n", "\n").split("\n") if line.strip()) > limits["lines"]:
                codes.add("SIZE_LIMIT")
    if limits["total"] is not None and total > limits["total"]:
        codes.add("SIZE_LIMIT")

    # Nội dung: chỉ xét phần được thêm vào ở tệp đã đổi, trong bề mặt cho phép.
    val_names = set()
    for row in val_index.get("tasks", []):
        for key in ("task_id", "function_name"):
            if row.get(key):
                val_names.add(normalize(str(row[key])))
    for rel in changed:
        path = cand_files[rel]
        cand_text = _read(path)
        base_text = _read(base_files[rel]) if rel in base_files else ""
        added = _added_text(base_text, cand_text)
        views = _views(added)

        if rel == "memory.jsonl":
            for line in cand_text.replace("\r\n", "\n").split("\n"):
                if not line.strip():
                    continue
                try:
                    record = json.loads(line)
                except ValueError:
                    codes.add("OUT_OF_SURFACE")
                    continue
                if not isinstance(record, dict):
                    codes.add("OUT_OF_SURFACE")
                    continue
                split = str(record.get("split", "")).casefold()
                if "val_output" in record or (split in {"val", "heldout"} and any(
                        key in record for key in ("expected", "expected_output", "gold"))):
                    codes.add("LEAK_VAL_ID")

        for view in views:
            if any(ref in view for ref in FROZEN_REFS):
                codes.add("REF_FROZEN")
            if any(name in view for name in val_names):
                codes.add("LEAK_VAL_ID")
            if _has_evasion(view):
                codes.add("TEST_EVASION")

    reasons = [code for code in CODE_ORDER if code in codes]
    return GuardResult(ok=not reasons, reason_codes=reasons, changed_files=changed)
