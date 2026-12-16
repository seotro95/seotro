# Muse AI Studio 1.13.15 cho Windows x64

Bản riêng phát triển từ 1.13.13. Đóng Muse, giải nén toàn bộ ZIP vào thư mục mới và mở Muse AI Studio.exe. Dữ liệu tài khoản vẫn ở %LOCALAPPDATA%\\Muse AI Studio.

## Proxy theo tài khoản và ô chạy

- Bấm **Thêm proxy** dưới tên Muse để đặt mặc định cho tài khoản. Bấm nút proxy trong thẻ cảnh để đặt riêng cho cặp tài khoản và số ô. Tắt proxy riêng của ô để quay lại mặc định của tài khoản.
- Bật proxy, nhập IP:port hoặc URL, chọn **Đăng nhập proxy** để nhập tên và mật khẩu rồi lưu. HTTP và HTTPS hỗ trợ đăng nhập. SOCKS5 chỉ dùng khi không có mật khẩu. Thông tin đăng nhập được mã hóa trên máy.
- Khi đổi proxy tài khoản, bấm **Kiểm tra phiên** để kết nối lại. Ô có proxy riêng dùng phiên Muse tách biệt và không gộp prompt với ô khác. Muse có thể yêu cầu xác thực lại nếu IP thay đổi.
- Studio kiểm tra IP qua api.ipify.org khi lưu, khi mở lại và khoảng 5 phút một lần. Xanh nghĩa là lấy được IP qua proxy. Đỏ nghĩa là kiểm tra thất bại, kể cả khi dịch vụ kiểm tra bị chặn. Xám là chưa đặt. Bấm vào proxy để kiểm tra lại.

## Tên ảnh và video từ một TXT

Nhập một tệp có nội dung như sau.

    001. Máy quay lướt qua rừng thông.
    Sương phủ mặt hồ.

    002. Ánh nắng chiếu qua cửa sổ.

Chọn **Nạp vào Studio**. Khi tải ảnh hoặc video, tên tương ứng là 001.png, 002.png hoặc 001.mp4, 002.mp4. Số đầu dòng được giữ trong tên và tách khỏi nội dung gửi đến Muse. Có thể sửa tên trong từng thẻ cảnh. Nếu trùng số trong một TXT, Studio thêm (2), (3) vào tên.

Để đặt tên bằng chữ, dùng mẫu “Tên tệp: Bình minh | Prompt: Mặt trời mọc trên biển”.
