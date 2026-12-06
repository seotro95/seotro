# Dance Editor

Tự ghép video nhảy theo danh sách nhạc và xuất MP4 H.264 ở 24 hoặc 15 fps.

## Mở ứng dụng

Cài Python 3.10 trở lên có Tkinter và FFmpeg có `libx264` và `drawtext`. Cả `ffmpeg` và `ffprobe` cần có trong PATH. Trên Windows, giải nén rồi mở `Khoi-dong.cmd`. Lần đầu, trình khởi động thử cài gói kéo thả vào thư mục riêng của Dance Editor. Nếu cài gói kéo thả không thành công, vẫn có thể dùng nút **Thêm tệp**.

Trên Linux/macOS, chạy `python3 app.py`. Kéo thả cần môi trường desktop và gói tùy chọn `tkinterdnd2` (cài bằng `python3 -m pip install -r requirements.txt` trong môi trường Python phù hợp). Các mẫu chữ trên Linux sử dụng `fc-match`. Nếu máy thiếu mẫu phù hợp, chọn tệp phông chữ riêng.

## Dựng và xuất

1. Thả từ một video và một bài hát trở lên vào hai danh sách tương ứng. Dùng ↑ và ↓ để chỉnh thứ tự. Ứng dụng bỏ toàn bộ âm gốc và cắt giây đầu của từng video.
2. Các bài hát nối liền theo thứ tự. Nếu hình ít hơn nhạc, ứng dụng lặp cả danh sách hình. Nếu hình dài hơn nhạc, ứng dụng rút ngắn các đoạn theo tỷ lệ để vẫn giữ từng video trong bản xuất.
3. Trong **Chọn sóng**, chọn **Neon theo bass** để có sóng xanh tím gần mép dưới, hoặc **Cột xanh theo bass** để có sóng gồm các cột rời. Cả hai đọc dải 30–175 Hz của các bài hát đang ghép. **Màu sóng** đổi màu chính. Mẫu Các lớp mẫu phát lặp; chọn một kiểu theo bass nếu muốn bám bài hát mới.
4. **Cắt và lưu mẫu từ clip** tách vùng sóng từ video nền đen. Chọn mốc, độ dài và vùng cắt theo phần trăm khung. Dùng **Chọn lớp sóng** để mở lại một mẫu trong thư viện hoặc một lớp MOV, WebM hoặc MP4 đã có. Bật **Đổi màu lớp sóng trong suốt** để đổi màu các mẫu đã tách. Thiết lập sóng được lưu tự động. Tùy chọn lưu lớp sóng riêng tạo `<tên-video>-song-nhac.mov` cạnh MP4.
5. Nhập chữ chính và tùy chọn tên kênh cố định ở góc trên phải. Chữ chính bắt đầu giữa màn hình, phía trên sóng. Mỗi 1 phút, chữ chuyển lên góc trên trái hoặc quay về vị trí gần sóng. Đổi **Đổi vị trí mỗi (phút)** hoặc nhập 0 để cố định chữ ở vị trí gần sóng. **Màu tên bài / chữ chính** và **Màu tên kênh góc phải** chỉnh độc lập. Có thể chọn kiểu chữ và phông `.ttf` hay `.otf`.
6. Chọn 16:9 hoặc 9:16, độ phân giải 720p, 1080p, 2K hoặc 4K, rồi bấm **Tự động edit và xuất MP4**. **Xuất nhanh** thử NVENC, Quick Sync hoặc AMF khi tìm thấy bộ mã hóa dùng được. Máy không dùng được GPU sẽ chọn x264 ultrafast. Để giảm thời gian và dung lượng tạm, có thể chọn 720p, 15 fps và tắt lưu lớp sóng riêng. 15 fps làm chuyển động kém mượt hơn 24 fps. Thời gian xuất còn phụ thuộc phần cứng và nguồn, đặc biệt ở 2K và 4K.

## Mẫu sóng, logo và xem thử

- Bấm **tro1**, **tro2** hoặc **tro3** trong phần **Sóng nhạc** để dùng mẫu đã lưu. Dùng **Nạp tro1–3…** để lần lượt chọn ba clip rồi cắt và lưu vào thư viện. Sau lần nạp đầu tiên, mẫu đầu tiên đã lưu được chọn tự động. Các mẫu 1–5 vẫn có trong danh sách **Chọn sóng**. Gói có sẵn 5 kiểu từ `waves/mau-cua-ban.mov`. **Mẫu sóng 3** giữ nguyên hình và màu của sóng tách từ clip (3). Các mẫu 1, 2, 4, 5 thay đổi màu, chiều cao hoặc hướng của cùng mẫu. Chọn một ô rồi bấm **Cắt và lưu mẫu từ clip…** để dùng clip nền đen của bạn cho ô đó. Giữ thư mục `waves` cạnh `app.py` sau khi giải nén.
- Chỉnh mã màu `#RRGGBB` trực tiếp hoặc bấm nút màu để mở bảng chọn. Ô cạnh mã hiển thị màu đang chọn.
- Dùng **Chọn ảnh hoặc logo…**, chọn một góc và chỉnh kích thước theo phần trăm cạnh ngắn của khung. PNG trong suốt giữ phần nền trong suốt. Logo ở góc trên phải nằm dưới tên kênh nếu có.
- Bấm **Xem thử trong tool** để xem đoạn dựng thử tối đa 6 giây, tắt tiếng. Bạn có thể phát, tạm dừng hoặc kéo thanh vị trí. Chỉnh chữ, sóng hoặc logo ở cửa sổ chính rồi bấm **Cập nhật xem thử**. Đoạn thử dùng bố cục của bản xuất, với chất lượng thấp hơn để mở nhanh.

## Nạp bộ sóng và xếp hàng tối đa 10 video

- **Nạp bộ mẫu 1–5…** nhận một hoặc nhiều clip nền đen, cắt theo vùng bạn chọn và lưu từng mẫu trong thư viện. Tên kết thúc bằng `(1)` đến `(5)` hoặc số 1–5 sau dấu cách, gạch ngang hay gạch dưới sẽ vào đúng ô. Clip không có số được xếp vào ô 5. Các ô đã nạp xuất hiện ở mọi dự án sau khi mở lại ứng dụng.
- Mở **Hàng đợi · 10 video**. Thiết lập từng dự án ở cửa sổ chính rồi bấm **Thêm dự án hiện tại** và chọn tên MP4 riêng. Bấm **Chạy hàng đợi** một lần. Mặc định là **1 luồng**: video tiếp theo tự bắt đầu sau khi mục trước kết thúc. Nếu cần xuất nhiều video cùng lúc, bạn vẫn có thể chọn 2–5 luồng. Các dự án giữ nguyên video, nhạc, sóng, chữ, logo và thiết lập xuất tại thời điểm thêm. Dự án đã xuất thành công được bỏ qua khi chạy lại hàng đợi.
- Mỗi luồng xử lý một video riêng. Chạy 5 luồng chia sẻ CPU, GPU và tốc độ ổ đĩa, nên thời gian của từng video phụ thuộc vào phần cứng và khối lượng hiệu ứng. Mức 1 giờ trong 2 phút chưa được xác nhận. Nếu ưu tiên hoàn tất một video sớm, chọn 1 luồng, bật **Xuất nhanh**, và chọn độ phân giải, số khung hình phù hợp.

### Xem video đã xuất

Bấm **Xem MP4** sau khi xuất. Trên Windows, nút này ưu tiên phát bằng Edge hoặc Chrome nếu có. Tệp `.mp4` chứa video hoàn chỉnh và nhạc. Tệp `-song-nhac.mov` chỉ chứa lớp sóng trong suốt để dựng lại. Một số trình phát, trong đó có các phiên bản MPC-HC tùy bộ giải mã, có thể không mở được lớp sóng.

Công cụ dòng lệnh dùng thư viện chuẩn Python:

```sh
python3 montage.py --video "video-1.mp4" --video "video-2.mp4" --music "bai-1.mp3" --music "bai-2.mp3" --output "video-ghep.mp4" --resolution 1080p --text "Tên kênh"
```

Chế độ cũ đổi góc rộng sang góc cận vẫn có ở `python3 single_app.py` hoặc `python3 dance_edit.py --help`.

## Phân tích clip tham chiếu

Clip thành phẩm dài 10 giây, ngang 1920×1080, 24 fps, âm thanh AAC 48 kHz.

| Mốc | Quan sát |
| --- | --- |
| 0–5,417 giây | Góc rộng thấy DJ, bàn điều khiển và bốn người múa phía sau. DJ được giữ gần giữa khung. |
| 5,458 giây | Cắt thẳng sang khung cận hơn. Cùng sân và dãy nhà xuất hiện ở hai phía điểm cắt. |
| 5,458–10 giây | Giữ góc cận, vẫn thấy nhóm múa và bối cảnh. Không thấy lớp chữ chèn hay chuyển cảnh chồng hình trong các khung đã đối chiếu. |

Dò tự động dải trầm cho khoảng 136 BPM. Đây là giá trị ước lượng từ âm thanh của bản xuất. Từ clip thành phẩm không xác định được mức zoom gốc, điểm đổi góc có trùng nhịp chủ ý, hay góc cận đến từ crop hoặc một nguồn hình khác. Preset dùng zoom 1,18× từ một tệp nguồn, mô phỏng bố cục quan sát được. Chọn footage đã có chủ thể gần giữa; ứng dụng không tự theo dõi người.
