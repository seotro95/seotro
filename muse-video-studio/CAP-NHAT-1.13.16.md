# Muse AI Studio 1.13.16 cho Windows x64

Đóng bản cũ, giải nén toàn bộ ZIP vào thư mục mới rồi mở Muse AI Studio.exe.

## Nhập proxy TXT

1. Chọn tài khoản và các ô cần chạy.
2. Bấm **Nhập proxy TXT** cạnh **Quản lý tài khoản**. Chọn một tệp TXT UTF-8, mỗi dòng một proxy.
3. Xem trước số dòng, số ô, tài khoản và địa chỉ. Bấm **Áp dụng cho … ô** để lưu và kiểm tra IP.

Các ô đang hiển thị được xếp theo số ô tăng dần. Ví dụ với ô 1, 3 và 7, ba proxy đầu tiên sẽ gán lần lượt cho 1, 3 và 7. Mỗi cấu hình gắn với đúng tài khoản và số ô. Proxy mặc định của tài khoản được giữ nguyên.

Dòng trống và dòng chú thích bắt đầu bằng # hoặc // được bỏ qua. Nếu thiếu, các ô còn lại giữ nguyên. Nếu dư, bỏ qua phần cuối tệp. Nếu có dòng sai trong phần được gán, hãy sửa đúng số dòng báo lỗi rồi chọn lại tệp.

## Dán một proxy

Mở proxy của tài khoản hoặc ô, bật proxy rồi dán một trong các mẫu dưới đây vào trường địa chỉ.

    host:port:user:pass
    host|port|user|pass
    host:port
    user:pass@host:port
    http://user:pass@host:port
    https://host:port
    socks5://host:port

Nếu không có giao thức, Studio dùng HTTP. Chromium hỗ trợ đăng nhập proxy HTTP và HTTPS. SOCKS5 dùng không mật khẩu. Tệp TXT gốc chứa mật khẩu dạng văn bản, nên cất riêng và không đăng lên GitHub.

Studio lưu cấu hình mã hóa trên máy và kiểm tra IP qua api.ipify.org. Xanh nghĩa là kiểm tra thành công. Đỏ nghĩa là không kiểm tra được kết nối.
