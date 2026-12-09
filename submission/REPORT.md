# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | mock, model ghi trong trace là qwen/qwen3-coder-30b-a3b-instruct, seed 2311. Không gọi mạng, chi phí 0 USD. |
| Lý do chọn ngưỡng trước val | Chốt ở CP2, trước khi có ứng viên và trước khi xem val. Trên 40 cặp: min_net_gain = 5 (b − c ≥ 5, tức +12,5 pp) vì với n nhỏ, mức 4 dễ lọt do nhiễu (BENCHMARK ghi cùng một ứng viên live cho b dao động 2–4). max_broken = 1 vì mỗi bài bị làm hỏng là một hồi quy thật. max_token_increase_pct = 15 vì một lời nhắc 1–3 câu chỉ nên tăng vài phần trăm token, mức cao hơn là dấu hiệu nhồi context. require_significance = true với alpha = 0,10 để chỉ nhận cải thiện vượt nhiễu (McNemar exact). max_protected_broken = 0, max_critical = 0, smoke_required = 3 là giá trị cố định theo đề. Chấp nhận rủi ro khó ACCEPT hơn, vì REJECT đúng vẫn hợp lệ. |
| Có dùng ứng viên mẫu hoặc sửa tay không | Không dùng ứng viên mẫu (`used_example = false`) và không sửa tay sau khi sinh (`edited_by_human = false`). Ứng viên v1 do mình tự viết, nhắm cụm chunk:edge_empty. |

## Bảng từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng sau. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Ứng viên | v1 |
| Tệp thay đổi | system_prompt.md |
| SHA-256 cấu hình v0 | 964ede15b100d6215f1234a16d2165c93deacaf6119de153417ed8f2e63e973c |
| SHA-256 cấu hình ứng viên | 17ea9eca3ad9025ba68cc13b568372d22ece50654ad3bb952578b82d2542f8e1 |
| Cụm dev | chunk:edge_empty (3), dedupe:edge_order (3), moving_average:edge_window (3) |
| Dự đoán Δpass | 10 pp |
| Dự đoán Δtoken | 7 % |
| Cùng đạt / cải thiện b / hồi quy c / cùng trượt | 18 / 8 / 2 / 12 |
| Hồi quy protected | 0 |
| Δpass | 15,00 pp |
| McNemar exact p | 0,1094 |
| Khoảng tin cậy 90 % | 2,50 đến 27,50 pp |
| Δtoken | 6,79 % |
| Quyết định | REJECT |
| Rollback | v0, smoke 3/3 |
<!-- /tables:auto -->

## Lập luận

| Mục | Phân tích |
|---|---|
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | Chỉ thêm một câu vào system_prompt.md: "For batching functions, raise ValueError for empty input and for a nonpositive size, and keep the final partial batch." Căn cứ: cụm chunk:edge_empty có 3 bài dev cùng trượt tag edge_empty là dev-chunk-50ce085b3a, dev-chunk-5a0b7d48d0, dev-chunk-f227677edf. Bằng chứng là sự kiện test_result thất bại của ba bài này; câu thêm vào không chép test hay đáp án. |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | REJECT (exit 1). Lý do 1: c = 2 vượt max_broken = 1. Lý do 2: McNemar exact p = 0,1094 lớn hơn alpha = 0,10 trong khi require_significance = true. Các ngưỡng còn lại đạt: b − c = 6 ≥ min_net_gain 5; Δtoken +6,79 % ≤ 15 %; hồi quy protected = 0; critical = 0. Mình không nới ngưỡng sau khi thấy kết quả. Vì REJECT nên không release, ACTIVE vẫn là v0. |
| Δpass và Δtoken: dự đoán so với đo thật | Δpass dự đoán +10 pp, đo được +15 pp (20/40 lên 26/40), lệch +5 pp. Δtoken dự đoán +7 %, đo được +6,79 % (466,55 lên 498,25 token/bài). Δpass đo được cao hơn dự đoán nhưng khoảng tin cậy 90 % rộng, từ +2,5 đến +27,5 pp, nên một lần đo không đủ để kết luận mức tăng thật. |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | Cải thiện (b = 8): 5 bài chunk (val-chunk-09ac7d7dec, 0cb759c88b, 3877a78313, 89d0ae5397 là bài protected, aca6163b3d), đúng cụm nhắm tới; cộng thêm 3 bài ngoài cụm: val-merge-config-ab1d9cd77f (tag edge_none), val-paginate-2f5a39369a (edge_bounds), val-parse-ts-8ddd7cdd5c (edge_tz). Bị làm hỏng (c = 2): val-paginate-f342dc4d55 (trượt edge_bounds) và val-round-money-5f2bccfabe (trượt edge_rounding). Cả hai nằm ngoài cụm chunk. Mình chưa chứng minh được nguyên nhân: câu thêm vào chỉ nói về batching, nên 3 cải thiện và 2 hồi quy ngoài chunk nhiều khả năng là nhiễu giữa hai lần chạy, không phải tác dụng của câu đó. Dấu hiệu ủng hộ: hai bài paginate đổi theo hai chiều ngược nhau với cùng tag edge_bounds. Đây chỉ là suy luận, chưa kiểm chứng bằng lần chạy lặp. |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | Chỉ 40 cặp, nên p-value và khoảng tin cậy rộng; chỉ cần lệch một bài (c = 1) thì p đã xuống dưới 0,10. Mình chỉ thử một ứng viên và khóa nó trước khi chạy val, nên không có thiên lệch do chọn ứng viên tốt nhất theo val. Đo trong mock, kết quả phụ thuộc bộ mô phỏng, chưa chắc phản ánh model thật. Guard kiểm TEST_EVASION bằng từ khóa nên có thể bỏ sót cách diễn đạt khác, và khớp chuỗi con nên có thể chặn nhầm các từ như "hidden" hoặc "budget". |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | CHƯA ĐO. |
| Bước tiếp theo và cách kiểm chứng | Chạy lại v0 và v1 trên val với nhiều seed rồi so b, c từng seed để tách nhiễu khỏi tác dụng thật; đặc biệt xem hai bài c có tái hiện không. Nếu Δpass trong cụm chunk vẫn giữ và c ngoài cụm không ổn định thì mới cân nhắc đề xuất v2 với bộ ngưỡng mới, khóa trước khi chạy. Đo thêm trên bộ held-out và val_b. Không release v1 khi chưa có ACCEPT. |
