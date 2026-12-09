import json
from dataclasses import dataclass


class SplitError(ValueError):
    pass


@dataclass
class Cluster:
    key: str
    task_ids: list[str]
    evidence: list[dict]
    hypothesis: str = ""
    split: str = "dev"


def load_dev_trace(path: str) -> list[dict]:
    """Đọc tệp UTF-8 JSONL tại path, trả danh sách object theo thứ tự tệp.

    Bỏ dòng trắng, tệp rỗng cho danh sách rỗng. Một dòng thiếu split hoặc
    có split khác dev làm hỏng cả lượt đọc và gây SplitError. Tệp thiếu gây
    OSError, JSON lỗi gây ValueError. Ví dụ 2 dòng dev và 1 dòng trắng cho 2 row.

    Xem docs/GUIDE.md § CP1, docs/CONTRACTS.md § Tác vụ và trace.
    """
    rows = []
    with open(path, encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            row = json.loads(line)
            if not isinstance(row, dict):
                raise ValueError(f"Dòng {number} không phải object JSON")
            if row.get("split") != "dev":
                raise SplitError(f"Dòng {number} có split {row.get('split')!r}, chỉ nhận dev")
            rows.append(row)
    return rows


def cluster_failures(rows: list[dict], min_size: int = 3) -> list[Cluster]:
    """Nhận trace dev và kích thước cụm tối thiểu, trả các Cluster tất định.

    Cụm dùng khóa family:tag đầu tiên, chỉ gồm tác vụ trượt, tính task_id
    duy nhất. Evidence lưu tối thiểu 2 event test_result thật dưới dạng
    {task_id, split, event}. hypothesis ban đầu rỗng. Loại cụm nhỏ hoặc
    thiếu evidence. Từ chối split khác dev bằng SplitError và min_size < 1
    bằng ValueError. Ví dụ 3 tác vụ cùng họ và tag đủ evidence tạo 1 cụm
    với min_size=3, còn 2 tác vụ tạo 0 cụm.

    Xem docs/GUIDE.md § CP1, docs/CONTRACTS.md § Hàm học viên.
    """
    if min_size < 1:
        raise ValueError("min_size phải >= 1")
    for row in rows:
        if row.get("split") != "dev":
            raise SplitError(f"Tác vụ {row.get('task_id')!r} có split {row.get('split')!r}, chỉ nhận dev")

    groups: dict[str, dict] = {}
    for row in rows:
        tags = row.get("failed_tags") or []
        if row.get("passed") or not tags:
            continue  # chỉ tác vụ trượt và có tag mới thuộc một cụm
        key = f"{row['family']}:{tags[0]}"
        group = groups.setdefault(key, {"task_ids": [], "evidence": []})
        if row["task_id"] in group["task_ids"]:
            continue  # task_id duy nhất
        events = [event for event in row.get("events", [])
                  if event.get("type") == "test_result" and not event.get("passed")]
        # Ưu tiên event trượt có nhắc đúng tag đã dùng làm khóa.
        matching = [event for event in events if tags[0] in (event.get("failed_tags") or [])]
        chosen = matching or events
        if not chosen:
            continue  # không có event thật làm bằng chứng thì không tính vào cụm
        group["task_ids"].append(row["task_id"])
        group["evidence"].extend({"task_id": row["task_id"], "split": row["split"], "event": event}
                                 for event in chosen)

    clusters = [Cluster(key=key, task_ids=group["task_ids"], evidence=group["evidence"], split="dev")
                for key, group in groups.items()
                if len(group["task_ids"]) >= min_size and len(group["evidence"]) >= 2]
    # Cụm lớn trước, cùng cỡ thì theo khóa, để thứ tự cố định giữa các lần chạy.
    clusters.sort(key=lambda cluster: (-len(cluster.task_ids), cluster.key))
    return clusters
