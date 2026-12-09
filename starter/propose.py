import json
import re
import shutil
from pathlib import Path

# Chỉ giữ các trường này của event khi đưa cho proposer, không để lộ gì khác của evaluator.
EVENT_FIELDS = ("suite", "passed", "attempt", "failed_tags")
SYSTEM_MESSAGE = ("Bạn đề xuất đúng một thay đổi nhỏ cho cấu hình của bugfix agent, dựa trên các cụm lỗi dev. "
                  "Trả về một đối tượng JSON với các khóa change_type, target_file, content, target_cluster, "
                  "hypothesis, predicted_delta_pp, predicted_token_change_pct.")

# Cho sẵn trong harness/proposals.py: schema Proposal, bộ đọc JSON nghiêm ngặt và
# hàm ghi diff cùng metadata. Nên đọc trước khi viết hai hàm bên dưới.
from harness.proposals import Proposal, parse_proposal, write_candidate_record


def build_reflection_prompt(clusters: list[dict], config_dir: Path, max_cards: int = 3) -> list[dict]:
    """Nhận các cụm dev và snapshot v0, trả messages chứa role và content.

    Message cuối có content là chuỗi JSON với 3 khóa split ("dev"), cards và
    config. Card lấy từ các cụm đầu danh sách theo đúng thứ tự nhận vào, tối
    đa min(3, max_cards) và không âm. Mỗi card có key, count (len task_ids) và
    events tóm tắt từ dev (chỉ giữ suite, passed, attempt, failed_tags).
    config ánh xạ đường dẫn tương đối (system_prompt.md, skills/*.md,
    memory.jsonl) sang nội dung của snapshot. Không gửi nội dung test hoặc
    metadata riêng của evaluator. Từ chối cụm ngoài dev
    bằng ValueError. Ví dụ 5 cụm dev với max_cards=9 cho tối đa 3 card.

    Xem docs/GUIDE.md § CP3, docs/CONTRACTS.md § Proposer.
    """
    for cluster in clusters:
        if cluster.get("split") != "dev":
            raise ValueError("Chỉ nhận cụm dev")
        if any(item.get("split") != "dev" for item in cluster.get("evidence", [])):
            raise ValueError("Evidence ngoài dev")

    cards = []
    for cluster in clusters[:max(0, min(3, max_cards))]:
        events = [{field: item["event"][field] for field in EVENT_FIELDS if field in item["event"]}
                  for item in cluster.get("evidence", [])]
        cards.append({"key": cluster["key"], "count": len(cluster["task_ids"]), "events": events})

    config_dir = Path(config_dir)
    config = {}
    for rel in ["system_prompt.md", "memory.jsonl", *sorted(
            path.relative_to(config_dir).as_posix() for path in (config_dir / "skills").glob("*.md"))]:
        path = config_dir / rel
        if path.is_file():
            config[rel] = path.read_bytes().decode("utf-8")

    body = json.dumps({"split": "dev", "cards": cards, "config": config}, ensure_ascii=False, sort_keys=True)
    return [{"role": "system", "content": SYSTEM_MESSAGE}, {"role": "user", "content": body}]


def make_candidate(proposal: Proposal, base_dir: Path, out_dir: Path) -> Path:
    """Áp Proposal lên bản sao snapshot base_dir và trả đường dẫn out_dir.

    Tạo đúng 1 thay đổi cấu hình, rồi gọi write_candidate_record(out_dir,
    proposal, before, after) với nội dung trước và sau của target_file để ghi
    diff cạnh out_dir và results/candidate.json. edit_prompt và add_skill thay
    hoặc tạo cả tệp, add_memory nối vào cuối memory.jsonl. Không sửa
    state.json: checksum memory do bước release tính lại, sửa ở đây sẽ thành
    tệp đổi thứ hai và bị guard từ chối. Giữ nguyên các tệp khác. Từ chối ghi đè thư mục
    ứng viên, skill trùng và thay đổi rỗng bằng ValueError. Lỗi đọc hoặc ghi
    có thể gây OSError. Ví dụ nối 3 dòng memory chỉ đổi 1 tệp và sinh 1 diff.

    Xem docs/GUIDE.md § CP3, docs/CONTRACTS.md § Proposer.
    """
    base_dir, out_dir = Path(base_dir), Path(out_dir)
    kind, target = proposal.change_type, proposal.target_file
    allowed = {"edit_prompt": target == "system_prompt.md", "add_memory": target == "memory.jsonl",
               "add_skill": bool(re.fullmatch(r"skills/[\w-]+\.md", target))}
    if not allowed.get(kind):
        raise ValueError("Loại thay đổi hoặc đường dẫn không hợp lệ")
    if out_dir.exists():
        raise ValueError("Thư mục ứng viên đã tồn tại, không ghi đè")

    source = base_dir / target
    before = source.read_bytes().decode("utf-8") if source.is_file() else ""
    if kind == "add_skill":
        if source.exists():
            raise ValueError("Skill đã tồn tại")
        after = proposal.content
    elif kind == "edit_prompt":
        after = proposal.content
    else:
        separator = "" if not before or before.endswith("\n") else "\n"
        after = before + separator + proposal.content.strip("\r\n") + "\n"
    if after == before:
        raise ValueError("Thay đổi rỗng")

    shutil.copytree(base_dir, out_dir)
    try:
        destination = out_dir / target
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(after.encode("utf-8"))  # ghi bytes để giữ LF trên mọi hệ điều hành
        write_candidate_record(out_dir, proposal, before, after)
    except BaseException:
        shutil.rmtree(out_dir, ignore_errors=True)
        raise
    return out_dir
