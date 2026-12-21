# Muse AI Studio 1.13.22 cho Windows x64

Bản nháp sửa lỗi những ô sau bị chặn khi Muse còn hiện ảnh của lượt trước trong ô soạn. Studio chờ cho ảnh biến mất, hoặc dùng nút gỡ đúng ảnh mà Studio đã gửi sau khi Muse xác nhận lượt đó. Văn bản và ảnh trong bản nháp thủ công được giữ.

Bản sửa sử dụng chung cho lượt một ô và lượt gộp, bao gồm video từ ảnh, ảnh tham chiếu và các yêu cầu gửi từ hàng chờ. Bài thử kiểm tra sáu ảnh đầu vào, sáu tệp video đúng ô và không gửi trùng.

Giải nén toàn bộ tệp ZIP rồi mở **Muse AI Studio.exe**. Nếu vẫn còn ảnh của lần chạy cũ trong ô soạn Muse, kiểm tra bản nháp và tự gỡ ảnh còn sót nếu không cần giữ. Chạy lại các ô báo lỗi **MUSE_DRAFT_EXISTS** vì chúng chưa gửi prompt. Với ô đã có clip bên Muse, dùng **Nhận lại từ Muse**.

Kết quả được xác minh bằng bài thử mô phỏng chạy trên bản Windows đóng gói. Chưa xác minh trên tài khoản Muse thật.
