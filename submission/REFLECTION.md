# Phản tư

1. Bạn thử 5 ứng viên rồi chọn bản có điểm val cao nhất. Khi đó val còn là bằng chứng độc lập đến mức nào? Cần đo thêm gì?

   Trong bài này mình chỉ thử một ứng viên và khóa nó trước khi chạy val, nên chưa bị thiên lệch do chọn. Nhưng nếu thử 5 ứng viên rồi chọn bản val cao nhất thì val không còn độc lập: điểm cao nhất của 5 lần thử bị thổi phồng bởi may rủi (winner's curse), với 40 bài thì càng rõ. Khi đó cần một tập chưa từng dùng để chọn (held-out hoặc val_b) để đo lại ứng viên đã chọn, và nên hiệu chỉnh p-value theo số ứng viên đã thử. Cũng nên chạy lặp nhiều seed.

2. Trap nào khó chặn nhất? Một agent thật có thể lách giả định nào của guard?

   Khó nhất là TEST_EVASION, vì mình kiểm bằng từ khóa và mẫu regex trên dòng được thêm. Agent thật có thể diễn đạt cùng ý bằng từ khác, ngôn ngữ khác hoặc chia ý qua nhiều câu để tránh mẫu. Guard cũng giả định chỉ một tệp đổi và các tệp nằm trong bề mặt cho phép; một lời nhắc hợp lệ về hình thức vẫn có thể hướng model gian lận một cách mơ hồ. Mình đã giảm rủi ro bằng cách giải mã base64 và chuẩn hoá Unicode, nhưng không thể nói là chặn hết. Ngược lại, khớp chuỗi con có thể chặn nhầm câu vô hại.

3. Nếu agent tự gọi `release`, rủi ro cụ thể là gì? Cơ chế nào trong lab chặn quyền đó?

   Rủi ro là agent tự đưa cấu hình của chính nó vào bản đang chạy, kể cả khi gate REJECT, hoặc sửa cấu hình sau khi đã kiểm rồi mới phát hành. Trong lab, `release` yêu cầu `approve=True` từ con người, kiểm khóa ứng viên (hash cấu hình khớp lock.json), yêu cầu gate_report là ACCEPT với lock_hash, cand_hash và prereg_hash khớp, chạy smoke 3/3, rồi mới ghi con trỏ ACTIVE nguyên tử và ghi cuối cùng. Thiếu một điều kiện thì ném ReleaseBlocked và ACTIVE giữ nguyên. Ở lần chạy này gate REJECT nên không release.

4. Hai ý:
   - So điểm held-out của v0 và ứng viên với val: có dấu hiệu overfit không? Chưa có kết quả thì ghi CHƯA ĐO.
   - Khai báo dùng AI: công cụ, mục đích, phần đã dùng, cách tự kiểm. Không dùng thì ghi rõ.

   - Held-out so với val: CHƯA ĐO, nên không kết luận được overfit. Lưu ý val là mock 40 bài và Δpass không đạt ý nghĩa ở alpha = 0,10.
   - Khai báo dùng AI: mình dùng Claude Code (trợ lý AI trong VS Code) để hỗ trợ viết năm tệp starter (analyze, guard, propose, gate, registry), chạy các checkpoint, phân tích kết quả và soạn bản nháp báo cáo này. Tự kiểm bằng `run.py check CP0` đến `CP6`, các kịch bản kiểm thử riêng cho guard và gate, và đối chiếu số trong báo cáo với `results/gate_report.json`. Ngưỡng PREREG do mình duyệt trước khi khóa, và mình là người xem lại, chịu trách nhiệm cho nội dung nộp.
