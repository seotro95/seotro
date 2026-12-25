# Dance Editor

Tự ghép video nhảy theo danh sách nhạc và xuất MP4 H.264 ở 24 hoặc 15 fps.

## Ghi MP4 trực tiếp

Khi dùng Turbo với sóng mẫu, sóng riêng hoặc tắt sóng, danh sách khác định dạng được xử lý tối đa bốn bài cùng lúc. Ứng dụng giữ các bài AAC-LC tương thích và chuyển các bài còn lại sang AAC ở mức đặt 320 kb/s. Dòng **đổi 1/10 bài** nghĩa là chỉ một bài được mã hóa lại. Nếu không thể nối an toàn, ứng dụng dùng chế độ tương thích và mã hóa lại danh sách.

Chọn **Đặt Turbo**, tắt âm thanh video gốc và bỏ lưu MOV. Với vòng hình phù hợp và các bài M4A AAC-LC cùng cấu hình, ứng dụng ghi trực tiếp dữ liệu hình và nhạc vào MP4. Xem kết quả ở dòng trạng thái **Ghi trực tiếp** và **AAC gốc**. Khi cần trộn tiếng hoặc đổi định dạng, âm thanh được mã hóa lại. Tốc độ phụ thuộc vào ổ ghi và dung lượng MP4.

Nút **Xóa sóng** gỡ lớp sóng và tắt lưu MOV, giữ nguyên tệp nguồn. Dùng thanh cuộn hoặc **Đến phần xuất MP4** để di chuyển trong cửa sổ nhỏ.

## Mở ứng dụng

Cài Python 3.10 trở lên có Tkinter và FFmpeg có `libx264` và `drawtext`. Cả `ffmpeg` và `ffprobe` cần có trong PATH. Trên Windows, giải nén rồi mở `Mo-Dance-Editor.pyw` bằng Python windowed. Cách này không mở cửa sổ CMD. Khi cần, trình khởi động thử cài gói kéo thả ở chế độ ẩn vào thư mục riêng của Dance Editor. Vẫn có thể dùng nút **Thêm tệp** nếu không cài được. `Khoi-dong.cmd` là lối mở dự phòng và có thể lóe cửa sổ lệnh lúc khởi động.

Trên Linux/macOS, chạy `python3 app.py`. Kéo thả cần môi trường desktop và gói tùy chọn `tkinterdnd2` (cài bằng `python3 -m pip install -r requirements.txt` trong môi trường Python phù hợp). Các mẫu chữ trên Linux sử dụng `fc-match`. Nếu máy thiếu mẫu phù hợp, chọn tệp phông chữ riêng.

## Turbo và mẫu sóng mới

- Sau khi áp dụng mẫu, bấm **Đặt Turbo · chữ đứng yên** rồi bấm **Tự động edit và xuất MP4**. Turbo đặt số phút đổi chữ về 0, lặp lớp sóng theo hình và tắt tệp MOV riêng. Vẫn hiển thị sóng trong MP4. Để chữ di chuyển lại, nhập 1 vào **Chữ chính đổi mỗi (phút)**.
- Với tối đa 4 clip có thời lượng chính xác, dùng Cắt thẳng, lặp cả danh sách, không lặp xuôi ngược, tiếng gốc tắt và đủ nhạc để lặp, Turbo có thể dựng trực tiếp từ nguồn, không ghi video trung gian. Tốc độ thực tế tùy CPU, GPU và ổ lưu.
- Bản ZIP chứa 31 mẫu. Các mẫu HD số 20–31 là hoạt ảnh đồ họa trong suốt 960 × 160, lặp mỗi 4,5 giây. Chọn mẫu để thay tệp sóng riêng. Bỏ **Dùng màu tùy chỉnh** để giữ dải màu gốc. **Tăng nét và độ rực của sóng** tăng tương phản màu và độ rõ nét trên lớp trong suốt, không đổi màu video nền. Các mẫu lặp không phân tích nhịp bài hát.

## Dựng và xuất

Danh sách **Video** hiện ảnh thu nhỏ và thời lượng của từng clip. Dưới danh sách có tổng thời lượng video nguồn trước khi cắt. Danh sách **Nhạc** hiện thời lượng từng bài và tổng thời lượng MP4 dự kiến theo nhạc, theo dạng giờ:phút:giây.

Bấm **Thêm thư mục…** trong mục **Video** để nạp các tệp MP4, MOV, MKV và WebM nằm trực tiếp trong thư mục. Tool sắp theo tên và phần số trong tên tệp, ví dụ `Clip 2.mp4` trước `Clip 10.mp4`.

Trong danh sách nhạc, kéo chuột trái qua tên bài hoặc thời lượng để bôi chọn nhiều bài. Kéo cột ↕ để đổi thứ tự. Với video, kéo trực tiếp một dòng để di chuyển. Giữ Shift trong lúc kéo để chọn một dải. Giữ Ctrl để chọn từng mục hoặc dùng **Chọn tất cả** / Ctrl+A, rồi bấm **Xóa mục** hoặc phím Delete. Nút **Xóa cả hai danh sách** gỡ tất cả video và nhạc khỏi giao diện. Tệp nguồn vẫn nằm trên máy.

Khi xuất MP4 hoặc chạy hàng đợi, bạn vẫn có thể thay video, nhạc, chỉnh bố cục và mở bản xem thử. Mỗi tác vụ xuất dùng danh sách và bố cục vào lúc bấm xuất hoặc lúc thêm dự án vào hàng đợi.

1. Thêm video và bài hát vào hai danh sách tương ứng. Có thể xuất chỉ với video khi chọn **Âm thanh video gốc → Bật**. Kéo ↕ hoặc dùng ↑ và ↓ để đổi thứ tự. Bạn cũng có thể nhấp đúp vào mục hoặc bấm **Đổi số video…** / **Đổi số bài…** để nhập vị trí mới. Tool tự đánh lại số và dùng thứ tự hiển thị khi ghép. Giữ mục đang kéo ở mép trên hoặc dưới để danh sách tự cuộn. Kéo vạch ngăn giữa hai khung để đổi độ rộng và dùng thanh cuộn ngang để xem tên tệp dài. Trong **Cắt và lặp video**, chọn riêng 0, 1 hoặc 2 giây ở **Cắt đầu** và **Cắt cuối**. Thiết lập áp dụng cho mỗi video, mặc định cắt 1 giây đầu. Mặc định tiếng gốc tắt. Chọn **Âm thanh video gốc → Bật** để trộn tiếng gốc với nhạc hoặc dùng riêng tiếng gốc khi danh sách nhạc trống.
2. Các bài hát nối liền theo thứ tự. Chọn một hoặc nhiều video rồi bấm **Lượt phát…** để đặt số lần phát trong danh sách. Nếu danh sách hình kết thúc trước nhạc, mục **Lặp khi còn nhạc** cho phép lặp cả danh sách hoặc lặp riêng Video 1, Video 2 hay một video khác. Nếu hình dài hơn nhạc, ứng dụng rút ngắn các đoạn theo tỷ lệ để vẫn giữ từng video trong bản xuất.
3. Trong **Chọn sóng**, gói đầy đủ có 19 mục **Gốc**, theo thứ tự video bạn đã gửi. Mỗi mục phát lặp đoạn hình cắt trực tiếp từ nguồn dài khoảng 4,5 giây, đã bỏ tiếng nguồn và nén lại khi đóng gói. Các mẫu có alpha trong suốt. Những cảnh nền, chữ và họa tiết tĩnh có thể nhận diện đã được tách khỏi đường sóng. Vì hình sóng và nền từng nằm chung trong một lớp, các điểm trùng màu có thể mất một phần ánh sáng viền khi tách. Chuyển động được giữ từ clip gốc nên không tự căn với nhịp của bài nhạc mới. Giữ cả thư mục `waves` cạnh `app.py` sau khi giải nén.
4. Muốn dùng lớp sóng video riêng, bấm **Chọn lớp sóng** hoặc **Cắt và lưu mẫu từ clip…**. Lớp video tự nhập phát lặp theo chuyển động gốc. Tùy chọn **Lưu lớp sóng để dựng lại** tạo `<tên-video>-song-nhac.mov` cạnh MP4.
5. Nhập chữ chính và tùy chọn tên kênh cố định ở góc trên phải. Chữ chính bắt đầu giữa màn hình, phía trên sóng. Mỗi 1 phút, chữ chuyển lên góc trên trái hoặc quay về vị trí gần sóng. Đổi **Đổi vị trí mỗi (phút)** hoặc nhập 0 để cố định chữ ở vị trí gần sóng. **Màu tên bài / chữ chính** và **Màu tên kênh góc phải** chỉnh độc lập. Có thể chọn kiểu chữ và phông `.ttf` hay `.otf`.
6. Chọn 16:9 hoặc 9:16, độ phân giải 720p, 1080p, 2K hoặc 4K, rồi bấm **Tự động edit và xuất MP4**. **Xuất nhanh** thử NVENC, Quick Sync hoặc AMF khi tìm thấy bộ mã hóa dùng được. Máy không dùng được GPU dùng x264 ultrafast cho bản xuất nhanh dưới 4 vòng hoặc khi dựng toàn bộ, và veryfast cho bản lặp dài để giảm dung lượng. Để giảm thời gian và dung lượng tạm, có thể chọn 720p, 15 fps và tắt lưu lớp sóng riêng. 15 fps làm chuyển động kém mượt hơn 24 fps. Thời gian xuất còn phụ thuộc phần cứng và nguồn, đặc biệt ở 2K và 4K. Khi cần, chế độ nhanh ghép trực tiếp tối đa bốn clip có đủ hình cho bản xuất để bỏ bước mã hóa trung gian. Khi chỉ có một video và vòng lặp khớp độ dài clip sau cắt, ứng dụng dựng thẳng từ nguồn có thời lượng chính xác để tránh mã hóa hai lần. Nếu GPU gặp lỗi khi dựng vòng, ứng dụng thử lại vòng đó bằng CPU. Phần trăm hiện theo thời lượng MP4 đã mã hóa; tool báo 100% sau khi kiểm tra và lưu tệp thành công.

### Xuất nhanh · Lớp 16

Khi ghép lặp, tool dành sẵn chỗ cho mục lục MP4 để tránh di chuyển toàn bộ video khi hoàn tất. Sau khi xuất, xem thời gian chuẩn bị đầu vào, dựng hình, ghép và kiểm tra MP4. Nếu tool báo dựng toàn bộ, tác vụ đó không dùng vòng lặp nhanh.

Với chữ đổi vị trí và chế độ chỉ xuất MP4, ứng dụng giữ tối đa một đoạn hình đã mã hóa trong bộ nhớ (tối đa 128 MiB). Giữ cửa sổ mở khi đổi nhạc. Nếu phần hình, clip đã chuẩn bị và các thiết lập dựng vẫn khớp, ứng dụng dùng lại đoạn hình. Vẫn cần thời gian chuẩn bị từng clip, xử lý nhạc và ghi MP4. Đóng ứng dụng sẽ xóa bộ nhớ tạm. Tắt MOV giúp giảm lượng dữ liệu ghi, mức tăng tốc tùy máy.

Với 2 clip dài 10 giây, cắt đầu 1 giây, để **Cả danh sách**, **Cắt thẳng**, tắt lặp xuôi ngược và tiếng gốc. Chọn **Xuất nhanh · Lớp 16** và **Tăng tốc chữ đổi chỗ**. Giữ nguyên 2K, 24 fps và chữ đổi mỗi phút. Nếu ô mẫu là Tắt nhưng có tên sóng riêng, tool vẫn ghép sóng riêng. Chọn lại Tắt trong danh sách mẫu để gỡ tệp sóng. Bỏ chọn **Lưu thêm MOV** nếu chỉ cần MP4, sóng trong MP4 vẫn giữ nguyên.

Với cấu hình trên và danh sách nhạc dài hơn 4 phút 1 giây, ứng dụng mã hóa hai vòng 18 giây cho hai vị trí chữ và sáu đoạn chuyển động dài một giây. Sau đó ứng dụng nối các đoạn theo đúng thời gian của nhạc. Sóng riêng bắt đầu lại sau mỗi vòng 18 giây, kể cả khi lưu thêm MOV. Bỏ chọn tăng tốc chữ đổi chỗ để sóng riêng chạy liên tục. Nếu thời lượng clip không tròn giây hoặc bố cục khác, ứng dụng có thể dùng vòng dài hơn hoặc dựng toàn bộ.

Nhạc M4A mono hoặc stereo AAC-LC cùng cấu hình được ghép trực tiếp nếu đủ điều kiện. Khi không tương thích, ứng dụng chuyển sang giải mã và mã hóa AAC ở mức đặt 320 kb/s. Tốc độ còn phụ thuộc dung lượng ghi ra, nhất là khi lưu thêm MOV trên ổ đĩa chậm.

**Xuất nhanh cho video lặp** dựng một vòng hình rồi sao chép các khung đã mã hóa tới hết nhạc. Giữ nguyên độ phân giải, tốc độ khung hình và thứ tự clip. Có thể lưu cả sóng mẫu trong tệp MOV riêng. Bỏ chọn lưu MOV nếu chỉ cần MP4 để giảm dung lượng và thời gian ghi đĩa.

- Mặc định **Lặp sóng mẫu từ đầu mỗi vòng video** đồng bộ lại sóng đi kèm khi hình lặp. Tắt nếu cần sóng chạy liên tục. Khi đó ứng dụng tìm chu kỳ chung của hình và sóng. Mẫu bố cục cũ giữ cách chạy liên tục.
- Nhạc phải dài ít nhất hai vòng, mỗi vòng tối đa 10 phút. Tắt âm thanh video gốc. Để chữ đứng yên, đặt số phút đổi vị trí là 0.
- **Tăng tốc chữ đổi chỗ** bật mặc định, kể cả khi mở mẫu cũ chưa có tùy chọn này. Khi dùng Cắt thẳng, tắt tiếng video gốc, chọn cả danh sách, tắt lặp xuôi ngược và dùng tệp sóng hoặc tắt sóng, tool ưu tiên tìm chu kỳ chung của chữ, hình và sóng. Nếu không có chu kỳ chung đủ ngắn, tool có thể bắt đầu lại hình và sóng giữa một cảnh sau khi đã phát hết danh sách video ít nhất một lần. Bỏ chọn nếu cần giữ mạch hình và sóng liên tục. Nhạc không bị lặp theo hình.
- Ví dụ với chữ đổi mỗi phút và danh sách clip dưới hai phút, tool có thể dựng 121 giây đầu rồi lặp từ giây 1 để giữ chuyển động chữ ở mốc 2 phút. Cách này cần nhạc dài ít nhất 241 giây. Khi có chu kỳ chung phù hợp, thời lượng vòng có thể khác.
- Sóng phân tích âm thanh, lặp riêng một clip hoặc trộn tiếng gốc có thể cần dựng toàn bộ. Sau khi xuất, xem **Thời gian xuất** để đo tốc độ. **Video dài** là độ dài thành phẩm.

## Mẫu sóng, logo và xem thử

- Bật **Lặp xuôi–ngược** ngay dưới hình xem thử hoặc trong **Cắt và lặp video**. Danh sách chạy xuôi rồi phát ngược cả hình lẫn thứ tự clip. Tool bỏ khung hình trùng ở hai đầu vòng lặp. Với lựa chọn **Cắt thẳng**, chế độ này dùng hòa tan ngắn giữa các clip nếu chúng đủ dài. Nhạc tiếp tục chạy xuôi và tiếng gốc tạm tắt trong lượt ngược. Mẫu bố cục có thể lưu tùy chọn này.
- Trong mục **Sóng nhạc** ngay dưới hình xem thử, bấm **Nhập sóng…** để chọn tệp MOV, WebM, MP4 hoặc MKV. Kéo khung để đổi vị trí hoặc dùng **Phóng to** và **Thu nhỏ** để đổi kích thước theo tỷ lệ. **Xóa sóng** chỉ gỡ sóng khỏi video hiện tại. Trong **Tách nền…**, dùng **Tăng nét sóng** để làm rõ phần viền còn mờ sau khi bỏ nền.
- Nhập **Tên sóng** rồi bấm **Lưu sóng** để lưu tệp MOV có alpha với màu và nền đã chỉnh. Tệp hiện ngay trong **Sóng đã lưu**. Dùng **Lưu ở…** để chọn thư mục khác hoặc **Lưu mẫu** để lưu cả vị trí và kích thước trong bố cục.

- Chọn **Chuyển cảnh** ở khu vực xuất video. Có 10 hiệu ứng gồm Hòa tan, Qua nền đen, Qua nền trắng, Quét sang trái, Quét sang phải, Quét lên trên, Trượt sang trái, Mở vòng tròn, Tỏa theo vòng và Vỡ điểm ảnh. Chọn **Cắt thẳng** để ghép như cũ. Chuyển cảnh áp dụng giữa các clip liên tiếp trong danh sách và kéo dài tối đa khoảng nửa giây, tùy độ dài clip. Khi lặp danh sách, từ clip cuối về clip đầu dùng cắt thẳng. Lựa chọn được áp dụng trong bản xem thử, bản xuất và mẫu bố cục đã lưu.
- Bấm **Màu sóng…** ngay trong bản xem thử hoặc nhấp chuột phải lên vùng sóng. Kéo các tay nắm ở cạnh hoặc góc để đổi kích thước và kéo trong khung để đổi vị trí. Khung sóng có thể vượt mọi mép video. Khi sóng nằm hẳn bên ngoài, dùng tay nắm ở mép để kéo vào hoặc bấm **Khôi phục khung sóng**.
- Bản xem thử cập nhật chữ khi bạn sửa ở cửa sổ chính hoặc ngay cạnh video. Chọn **Tên kênh · cố định** để chỉnh khung tên kênh trong khi vẫn xem vị trí hiện tại của chữ chính.
- Chỉnh mã màu `#RRGGBB` trực tiếp hoặc bấm nút màu để mở bảng chọn. Ô cạnh mã hiển thị màu đang chọn.
- Dùng **Chọn ảnh hoặc logo…**, chọn một góc và chỉnh kích thước theo phần trăm cạnh ngắn của khung. PNG trong suốt giữ phần nền trong suốt. Logo ở góc trên phải nằm dưới tên kênh nếu có.
- Bấm **Xem thử trong tool** để xem đoạn dựng thử tối đa 6 giây, tắt tiếng. Bạn có thể phát, tạm dừng hoặc kéo thanh vị trí. Kéo phía trong khung để di chuyển cả sóng. Kéo tay nắm hai bên để đổi chiều ngang, kéo tay nắm phía trên để đổi chiều cao, hoặc kéo góc để đổi cả hai. Khung điều chỉnh di chuyển theo chuột và hình xem thử được tạo lại khi thả. Kích thước và vị trí đã chọn được áp dụng cho lần xuất tiếp theo. Dùng **Khôi phục khung sóng** để quay lại bố cục mặc định. Bấm **Sửa chữ** hoặc nhấp đúp vào vùng chữ trên video để mở bảng văn bản ngay bên cạnh. Có thể sửa nội dung, tên kênh, mẫu chữ, phông chữ, màu riêng, cỡ chữ và số phút đổi vị trí. Kéo bên trong khung màu vàng của chữ chính hoặc khung màu xanh của tên kênh để di chuyển. Kéo góc dưới phải của từng khung để phóng to hoặc thu nhỏ. Cỡ chữ tính theo phần trăm cạnh ngắn khung hình xuất. Nếu các khung chồng lên nhau, chọn đối tượng cần sửa trong danh sách dưới hình. Chọn **Chữ chính · vị trí đầu**, **Chữ chính · vị trí đổi** hoặc **Tên kênh · cố định** để chỉnh từng vị trí, rồi kéo khung hoặc bấm **Đặt chữ trên hình** và bấm vào tâm mới. Khi xuất, chữ chính luân phiên giữa hai vị trí theo số phút đã nhập. Tên kênh cố định. Đặt thời gian đổi bằng 0 nếu muốn chữ chính luôn đứng ở vị trí đầu. Video thử tự cập nhật sau khi dừng nhập. Khi chỉnh logo ở cửa sổ chính, bấm **Cập nhật xem thử**. Đoạn thử dùng bố cục của bản xuất, với chất lượng thấp hơn để mở nhanh.

## Lưu và dùng lại mẫu bố cục

Nhập **Tên mẫu** và bấm **Lưu mẫu** ở màn hình chính hoặc cửa sổ xem thử. Mẫu lưu lại khung hình, sóng, chữ, hai vị trí đổi của chữ chính, tên kênh, logo, phông chữ và thiết lập xuất. Logo, phông chữ tự chọn và lớp sóng riêng được sao chép vào thư viện mẫu trên máy để dùng lại khi tệp nguồn đã di chuyển.

Lần sau, chọn mẫu trong **Mẫu đã lưu**, rồi thêm video và nhạc mới để xuất. Mẫu bố cục chỉ lưu phần thiết lập. Danh sách video, nhạc và tệp MP4 không nằm trong mẫu.

Để gỡ một mẫu khỏi danh sách, chọn mẫu trong **Mẫu đã lưu**, bấm **Xóa mẫu** rồi xác nhận.

## Xếp hàng tối đa 10 video

- Bấm **Thêm vào hàng chờ…** ở màn hình chính và chọn tên MP4. Nếu đang xuất, dự án mới sẽ chờ và tự xuất tiếp. Khi dùng **1 luồng**, các mục chạy lần lượt theo thứ tự thêm.
- Bấm **Dừng xuất** để dừng tác vụ xuất đang chạy và tạm ngưng hàng chờ. Các mục chưa chạy vẫn còn trong hàng đợi. Để chạy lại, mở **Hàng đợi · 10 video** và bấm **Chạy hàng đợi**. Mục đã dừng trong hàng đợi sẽ xuất lại từ đầu.
- Mở **Hàng đợi · 10 video**. Thiết lập từng dự án ở cửa sổ chính rồi bấm **Thêm dự án hiện tại** và chọn tên MP4 riêng. Bấm **Chạy hàng đợi** một lần. Mặc định là **1 luồng**, các video xuất lần lượt. Chọn từ **2 đến 10 luồng** để xuất đồng thời. Các dự án giữ nguyên video, nhạc, sóng, chữ, logo và thiết lập xuất tại thời điểm thêm. Dự án đã xuất thành công được bỏ qua khi chạy lại hàng đợi.
- Mỗi luồng xử lý một video riêng. Các luồng chia sẻ CPU, GPU và tốc độ ổ đĩa, nên thời gian của từng video phụ thuộc vào phần cứng và khối lượng hiệu ứng. Nếu ưu tiên hoàn tất một video sớm, chọn 1 luồng, bật **Xuất nhanh**, và chọn độ phân giải, số khung hình phù hợp.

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
