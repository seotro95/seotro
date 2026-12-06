# Dance Editor

Tự ghép video nhảy theo danh sách nhạc và xuất MP4 H.264 ở 24 fps.

## Mở ứng dụng

Cài Python 3.10 trở lên có Tkinter và FFmpeg có `libx264` và `drawtext`. Cả `ffmpeg` và `ffprobe` cần có trong PATH. Trên Windows, giải nén rồi mở `Khoi-dong.cmd`. Lần đầu, trình khởi động thử cài gói kéo thả vào thư mục riêng của Dance Editor. Nếu cài gói kéo thả không thành công, vẫn có thể dùng nút **Thêm tệp**.

Trên Linux/macOS, chạy `python3 app.py`. Kéo thả cần môi trường desktop và gói tùy chọn `tkinterdnd2` (cài bằng `python3 -m pip install -r requirements.txt` trong môi trường Python phù hợp). Các mẫu chữ trên Linux sử dụng `fc-match`. Nếu máy thiếu mẫu phù hợp, chọn tệp phông chữ riêng.

## Dựng và xuất

1. Thả từ một video và một bài hát trở lên vào hai danh sách tương ứng. Dùng ↑ và ↓ để chỉnh thứ tự. Ứng dụng bỏ toàn bộ âm gốc và cắt giây đầu của từng video.
2. Các bài hát nối liền theo thứ tự. Nếu hình ít hơn nhạc, ứng dụng lặp cả danh sách hình. Nếu hình dài hơn nhạc, ứng dụng rút ngắn các đoạn theo tỷ lệ để vẫn giữ từng video trong bản xuất.
3. Chọn kiểu và màu sóng do ứng dụng tạo, hoặc thêm lớp sóng MOV, WebM hoặc MP4 đã có. Lớp thêm giữ màu và độ trong suốt sẵn có của nó. Thiết lập sóng được lưu tự động cho lần mở sau. Mặc định, ứng dụng cũng lưu riêng lớp sóng thành `<tên-video>-song-nhac.mov` cạnh MP4 để dùng lại. Lớp sóng tạo sẵn có nền trong suốt.
4. Nhập văn bản hoặc tên kênh tùy chọn. Chọn màu chữ và mẫu chữ riêng, hoặc chọn phông `.ttf` hay `.otf`.
5. Chọn khung ngang 16:9 hoặc dọc 9:16 và độ phân giải 720p, 1080p, 2K (2560×1440) hoặc 4K (3840×2160). Bấm **Tự động edit và xuất MP4** và chọn nơi lưu. Ứng dụng giữ đủ hình bằng cách thêm viền đen nếu tỷ lệ nguồn khác khung xuất.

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
