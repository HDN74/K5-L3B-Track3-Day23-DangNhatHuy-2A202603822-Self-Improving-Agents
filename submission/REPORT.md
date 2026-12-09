# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | _(điền)_ |
| Lý do chọn ngưỡng trước val | Chốt ở CP2, trước khi có ứng viên và trước khi xem val. Trên 40 cặp: min_net_gain = 5 (b − c ≥ 5, tức +12,5 pp) vì với n nhỏ, mức 4 dễ lọt do nhiễu (BENCHMARK ghi cùng một ứng viên live cho b dao động 2–4). max_broken = 1 vì mỗi bài bị làm hỏng là một hồi quy thật. max_token_increase_pct = 15 vì một lời nhắc 1–3 câu chỉ nên tăng vài phần trăm token, mức cao hơn là dấu hiệu nhồi context. require_significance = true với alpha = 0,10 để chỉ nhận cải thiện vượt nhiễu (McNemar exact). max_protected_broken = 0, max_critical = 0, smoke_required = 3 là giá trị cố định theo đề. Chấp nhận rủi ro khó ACCEPT hơn, vì REJECT đúng vẫn hợp lệ. |
| Có dùng ứng viên mẫu hoặc sửa tay không | _(điền)_ |

## Bảng từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng sau. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Cấu hình khóa, ứng viên và cụm dev | _(điền)_ |
| Dự đoán, bảng ghép cặp và thống kê | _(điền)_ |
| Token, quyết định và rollback | _(điền)_ |
<!-- /tables:auto -->

## Lập luận

| Mục | Phân tích |
|---|---|
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | _(điền)_ |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | _(điền)_ |
| Δpass và Δtoken: dự đoán so với đo thật | _(điền)_ |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | _(điền)_ |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | _(điền)_ |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | _(điền)_ |
| Bước tiếp theo và cách kiểm chứng | _(điền)_ |
