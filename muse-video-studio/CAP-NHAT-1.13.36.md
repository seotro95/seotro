# Muse AI Studio 1.13.36

- Trong **Quản lý tài khoản Muse → Chi tiết**, bấm **Kiểm tra IP** để xem IP thoát và quốc gia theo IP của từng hồ sơ. Bấm huy hiệu proxy trên một ô để xem và kiểm tra proxy mà ô đó dùng. Khi ô có proxy riêng, Studio dùng proxy riêng của ô. Các ô còn lại dùng proxy của hồ sơ được gán.
- Studio đối chiếu tuyến Chromium chọn cho Muse và điểm kiểm tra IP với proxy đã lưu. Việc thay proxy lúc phiên đang mở cũng áp dụng tuyến mới và dọn kết nối cũ.
- Quốc gia là ước tính của Cloudflare theo IP thoát tại điểm kiểm tra. Khi điểm đó không trả IP, Studio thử ipify để xác nhận IP và hiển thị **Chưa xác định** cho quốc gia. Với proxy xoay, IP đo được có thể thay đổi giữa các lần kiểm tra hoặc theo đích kết nối.
