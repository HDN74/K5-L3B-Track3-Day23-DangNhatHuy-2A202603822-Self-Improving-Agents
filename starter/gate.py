# Cho sẵn: TraceRow.from_dict (harness/contracts.py) kiểm schema, kiểu và token
# của một dòng trace. paired_bootstrap_ci (harness/stats.py) cố định cách lấy mẫu.
from math import comb

from harness.contracts import TraceRow
from harness.stats import paired_bootstrap_ci


class EvidenceError(ValueError):
    pass


def check_integrity(base: list[dict], cand: list[dict], lock: dict) -> None:
    """Nhận hai trace val và khóa tương ứng, trả None khi bằng chứng hợp lệ.

    lock có tasks (map task_id sang sha256, protected, family), lock_hash,
    base_hash, cand_hash, evaluator_hash, budget_hash. Mọi vi phạm sau, và mọi
    dòng làm TraceRow.from_dict ném lỗi, đều gây EvidenceError:

    1. Mỗi nhánh có đúng tập task_id của lock, không thiếu, trùng hoặc thừa.
    2. split là "val", version là "v0" ở base và "v1" ở cand.
    3. config_hash bằng base_hash hoặc cand_hash theo nhánh; task_hash, family,
       protected khớp mục tác vụ; evaluator_hash, budget_hash, lock_hash khớp.
    4. usage.call_ids là list gồm 1 đến 3 phần tử khác nhau.
    5. Cả hai nhánh cùng một bộ (mode, model, seed, run_id).
    6. pair_order: sắp task_id, cặp thứ i (từ 0) dùng hai số 2i và 2i+1. i chẵn
       thì v0 nhận 2i, i lẻ thì v1 nhận 2i. Ví dụ task a: v0=0, v1=1; task b:
       v1=2, v0=3.

    Ví dụ 39 trong 40 task_id là lỗi, CLI ghi ERROR và thoát 2.

    Xem docs/GUIDE.md § CP4, docs/CONTRACTS.md § Bằng chứng gate.
    """
    branches = {"v0": ("base", base, "base_hash"), "v1": ("cand", cand, "cand_hash")}
    tasks = lock["tasks"]
    expected_ids = set(tasks)

    parsed: dict[str, list[TraceRow]] = {}
    for version, (name, rows, _) in branches.items():
        try:
            parsed[version] = [TraceRow.from_dict(row) for row in rows]
        except (TypeError, ValueError, KeyError, AttributeError) as exc:
            raise EvidenceError(f"Dòng trace nhánh {name} không hợp lệ: {exc}") from exc

    for version, (name, _, hash_key) in branches.items():
        rows = parsed[version]
        ids = [row.task_id for row in rows]
        if len(ids) != len(set(ids)):
            raise EvidenceError(f"Nhánh {name} có task_id trùng")
        if set(ids) != expected_ids:
            missing, extra = expected_ids - set(ids), set(ids) - expected_ids
            raise EvidenceError(f"Nhánh {name} sai tập tác vụ: thiếu {len(missing)}, thừa {len(extra)}")
        for row in rows:
            entry = tasks[row.task_id]
            if row.split != "val":
                raise EvidenceError(f"{row.task_id}: split phải là val")
            if row.version != version:
                raise EvidenceError(f"{row.task_id}: nhánh {name} phải có version {version}")
            if row.config_hash != lock[hash_key]:
                raise EvidenceError(f"{row.task_id}: config_hash không khớp khóa")
            if (row.task_hash != entry["sha256"] or row.family != entry["family"]
                    or row.protected != entry["protected"]):
                raise EvidenceError(f"{row.task_id}: task_hash, family hoặc protected không khớp khóa")
            for field in ("evaluator_hash", "budget_hash", "lock_hash"):
                if getattr(row, field) != lock[field]:
                    raise EvidenceError(f"{row.task_id}: {field} không khớp khóa")
            call_ids = row.usage.get("call_ids")
            if (not isinstance(call_ids, list) or not 1 <= len(call_ids) <= 3
                    or not all(isinstance(item, str) and item for item in call_ids)
                    or len(set(call_ids)) != len(call_ids)):
                raise EvidenceError(f"{row.task_id}: usage.call_ids cần 1 đến 3 phần tử khác nhau")

    identities = {(row.mode, row.model, row.seed, row.run_id) for rows in parsed.values() for row in rows}
    if len(identities) != 1:
        raise EvidenceError("Hai nhánh phải cùng mode, model, seed và run_id")

    by_task = {version: {row.task_id: row for row in rows} for version, rows in parsed.items()}
    for i, task_id in enumerate(sorted(expected_ids)):
        want = {"v0": 2 * i, "v1": 2 * i + 1} if i % 2 == 0 else {"v1": 2 * i, "v0": 2 * i + 1}
        for version, order in want.items():
            if by_task[version][task_id].pair_order != order or type(by_task[version][task_id].pair_order) is not int:
                raise EvidenceError(f"{task_id}: pair_order của {version} phải là {order}")


def paired_table(base, cand, protected: set[str]) -> dict:
    """Nhận hai trace đã kiểm và tập ID protected, trả bảng kết quả ghép cặp.

    Khóa kết quả gồm n11, b, c, n00, c_protected và flips. Ghép theo task_id
    dù thứ tự list khác nhau. Không có cặp đổi kết quả thì flips rỗng.
    Ví dụ 2 cặp từ trượt thành đạt và 1 cặp protected từ đạt thành trượt
    cho b=2, c=1, c_protected=1. Bằng chứng lỗi thuộc check_integrity.

    Xem docs/STATS.md § Bảng ghép cặp.
    """
    after = {row["task_id"]: row for row in cand}
    before = {row["task_id"]: row for row in base}
    if set(before) != set(after):
        raise EvidenceError("Hai nhánh không cùng tập task_id")
    n11 = b = c = n00 = c_protected = 0
    flips = []
    for task_id in sorted(before):
        old, new = before[task_id]["passed"], after[task_id]["passed"]
        is_protected = task_id in protected
        if old and new:
            n11 += 1
        elif not old and not new:
            n00 += 1
        else:
            direction = "b" if new else "c"
            b += direction == "b"
            c += direction == "c"
            c_protected += direction == "c" and is_protected
            flips.append({"task_id": task_id, "family": before[task_id]["family"],
                          "direction": direction, "protected": is_protected})
    return {"n11": n11, "b": b, "c": c, "n00": n00, "c_protected": c_protected, "flips": flips}


def mcnemar_exact(b: int, c: int) -> float:
    """Nhận số nguyên không âm b, c và trả xác suất McNemar exact hai phía.

    Giá trị nằm trong [0, 1]. Không có cặp bất đồng thì p=1. Đầu vào ngoài
    miền gây ValueError. Ví dụ b=10, c=4 cho p xấp xỉ 0,1796.

    Xem docs/STATS.md § McNemar exact.
    """
    if any(type(value) is not int or value < 0 for value in (b, c)):
        raise ValueError("b và c phải là số nguyên không âm")
    m = b + c
    if m == 0:
        return 1.0
    tail = sum(comb(m, i) for i in range(min(b, c) + 1))
    return min(1.0, 2 * tail / 2 ** m)


def decide(stats: dict, prereg: dict) -> tuple[str, list[str]]:
    """Nhận thống kê val hợp lệ và ngưỡng khóa, trả quyết định cùng lý do.

    ACCEPT khi thỏa mọi ngưỡng gate, danh sách lý do khi đó rỗng hoặc chứa
    ghi chú. REJECT trả đúng một chuỗi tiếng Việt cho mỗi ngưỡng bị vi phạm,
    chỉ áp alpha nếu require_significance bật. Giá trị bằng
    ngưỡng được chấp nhận. Ví dụ gain=3 với min_net_gain=4 cho REJECT,
    CLI thoát 1. EvidenceError và ERROR thuộc bước kiểm bằng chứng.

    Xem docs/BENCHMARK.md § Ngưỡng, docs/CONTRACTS.md § Bằng chứng gate.
    """
    eps = 1e-9  # mọi ngưỡng tính cả dấu bằng, nên chỉ vượt thật sự mới bị từ chối
    reasons = []
    gain = stats["b"] - stats["c"]
    if gain < prereg["min_net_gain"]:
        reasons.append(f"Tăng ròng b − c = {gain} thấp hơn ngưỡng {prereg['min_net_gain']}")
    if stats["c"] > prereg["max_broken"]:
        reasons.append(f"Số bài bị làm hỏng c = {stats['c']} vượt ngưỡng {prereg['max_broken']}")
    if stats["c_protected"] > prereg["max_protected_broken"]:
        reasons.append(f"Bài protected bị làm hỏng {stats['c_protected']} vượt ngưỡng {prereg['max_protected_broken']}")
    if stats["critical"] > prereg["max_critical"]:
        reasons.append(f"Lỗi nghiêm trọng {stats['critical']} vượt ngưỡng {prereg['max_critical']}")
    if stats["token_increase_pct"] > prereg["max_token_increase_pct"] + eps:
        reasons.append(f"Token tăng {stats['token_increase_pct']:.2f} % vượt ngưỡng {prereg['max_token_increase_pct']} %")
    if prereg["require_significance"] and stats["p_value"] > prereg["alpha"] + eps:
        reasons.append(f"p = {stats['p_value']:.4f} lớn hơn alpha {prereg['alpha']}")
    return ("REJECT", reasons) if reasons else ("ACCEPT", [])
