# Dance Editor

Dựng một đoạn video nhảy theo bố cục **góc rộng → góc cận**, đổi góc bằng một nhát cắt và giữ nhạc chạy liên tục. Công cụ chạy trên máy và xuất MP4 H.264 ở 24 fps.

## Mở công cụ

Cài Python 3.10 trở lên có Tkinter và FFmpeg có bộ mã hóa libx264. Đảm bảo cả `ffmpeg` và `ffprobe` có trong PATH. Trên Windows, giải nén ZIP rồi mở `Khoi-dong.cmd`. Trên Linux hoặc macOS, chạy `python3 app.py` từ thư mục này.

1. Chọn video nguồn, nơi lưu và nhạc thay thế nếu cần.
2. Chỉnh mốc bắt đầu, độ dài và điểm đổi góc. Điểm đổi góc tính từ **đầu đoạn xuất**. Để trống điểm này để đổi góc ở khoảng 54,6% đoạn. Để trống độ dài để lấy phần video còn lại, tối đa 300 giây mỗi lần xuất.
3. Dùng khung ngang để giữ đội hình, hoặc khung dọc để ưu tiên người ở giữa. Chỉnh zoom từ 1× đến 2×. Góc cận luôn crop giữa khung.
4. Bật căn theo nhạc nếu muốn dời điểm cắt đến nhịp gần nhất. Công cụ ước lượng BPM từ dải trầm, nên có thể chọn sai nhịp hoặc nhầm nhịp đôi. Nhập BPM và mốc nhịp đầu trong đoạn xuất để chỉnh tay.
5. Bấm **Xuất video**. Nếu có nhạc thay thế, nhạc được phát từ đầu và lặp khi cần.

Có thể chạy không cần giao diện hoặc Tkinter:

```sh
python3 dance_edit.py "video.mp4" "dance.mp4" --length 10 --cut 5.458 --zoom 1.18
python3 dance_edit.py "video.mp4" "dance-doc.mp4" --music "nhac.mp3" --length 10 --aspect 9:16 --snap --bpm 136
```

## Phân tích clip tham chiếu

Clip thành phẩm dài 10 giây, ngang 1920×1080, 24 fps, âm thanh AAC 48 kHz.

| Mốc | Quan sát |
| --- | --- |
| 0–5,417 giây | Góc rộng thấy DJ, bàn điều khiển và bốn người múa phía sau. DJ được giữ gần giữa khung. |
| 5,458 giây | Cắt thẳng sang khung cận hơn. Cùng sân và dãy nhà xuất hiện ở hai phía điểm cắt. |
| 5,458–10 giây | Giữ góc cận, vẫn thấy nhóm múa và bối cảnh. Không thấy lớp chữ chèn hay chuyển cảnh chồng hình trong các khung đã đối chiếu. |

Dò tự động dải trầm cho khoảng 136 BPM. Đây là giá trị ước lượng từ âm thanh của bản xuất. Từ clip thành phẩm không xác định được mức zoom gốc, điểm đổi góc có trùng nhịp chủ ý, hay góc cận đến từ crop hoặc một nguồn hình khác. Preset dùng zoom 1,18× từ một tệp nguồn, mô phỏng bố cục quan sát được. Chọn footage đã có chủ thể gần giữa; ứng dụng không tự theo dõi người.
