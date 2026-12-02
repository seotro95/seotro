SANA’A — GÓI SẢN XUẤT 21:42

BẮT ĐẦU DỰNG
KICH_BAN_ANH_21m42s.txt là bản kể tiếng Anh mới. KICH_BAN_ANH_CO_MOC.txt và LOI_DAN_ANH_CUES.srt chia lời dẫn thành các mốc khoảng ba đến mười giây. Voice Anh là trục thời gian của video chính.

PROMPTS gồm mười bốn TXT, mỗi TXT đúng mười prompt, đánh số liên tục một đến một trăm bốn mươi. Cảnh một đến một trăm ba mươi dùng đủ mười giây. Cảnh một trăm ba mươi mốt vẫn tạo nguồn mười giây nhưng lấy giây thứ tám đến thứ mười cho hai giây cuối. Tổng thời lượng hai mươi mốt phút bốn mươi hai giây.

Chín prompt cuối, số một trăm ba mươi hai đến một trăm bốn mươi, là phương án thay hình. Không nối thêm chúng vào cuối. DU_PHONG_132_140.csv ghi vị trí thay; EDL_131_CANH.csv ghi đoạn nguồn và timeline. Giữ nguyên voice khi thay hình.

Mỗi prompt đều ghi video không âm thanh, không lời nói và không hình trẻ em. Nhân vật, kể cả ở xa, phản chiếu hay trong hình tư liệu, phải rõ ràng ít nhất hai mươi lăm tuổi. Ưu tiên ngoại cảnh lịch sử, phố, mái, vườn, tay thợ và mô hình ngoài trời. Không cảnh phòng thí nghiệm hay nhà khoa học hiện đại.

5_TIEU_DE_5_PROMPT_THUMBNAIL.txt có năm tiêu đề Anh, nghĩa Việt, chữ đề xuất cho editor và năm prompt ảnh bìa. Chữ do editor thêm; không để AI tạo chữ giả.

HÌNH MINH HỌA VÀ NGUỒN
Cảnh AI là minh họa hoặc mô hình khái niệm, không phải ảnh khảo cổ xác thực, bằng chứng mới hay ghi hình hiện trạng. Editor thêm nhãn đúng loại. Các prompt ARCHIVE chỉ tạo ô trống để editor chèn ảnh tư liệu thật đã xác minh, kiểm tra quyền sử dụng và loại hoàn toàn hình trẻ em. Không tạo chữ Quran giả, bản vẽ cung điện có vẻ đo đạc chính xác, hoặc ảnh khám phá giả. Không dùng ảnh hư hại bịa đặt như sự kiện thật.

PHAN_TICH_BAI_NGUON.txt phân tích bản chép lời tiếng Tây Ban Nha đính kèm; không nhận là đã xem và đo từng khung video gốc. NGUON_VA_GIOI_HAN.txt và các bảng bằng chứng ghi những dữ kiện được đối chiếu và giới hạn.

VOICE VÀ KHẢ NĂNG TÁI SỬ DỤNG
Mười bảy bản ngôn ngữ được căn theo mười phần của bản Anh, với chín phần đầu hai phút và phần cuối ba phút bốn mươi hai giây. Đây là chuyển ngữ biên tập theo phần, không phải đồng bộ từng từ ở cùng một giây giữa mọi ngôn ngữ. Bản Anh có mốc lời dẫn ngắn dùng cho dựng chính; cần nghe rà nếu sử dụng làm phụ đề chính xác từng từ.

Tiếng Việt dùng Nam Minh. Riêng Henri vẫn vắng trong danh mục được làm mới; kế thừa Yves theo lựa chọn thay thế đã được người dùng chấp thuận ở tập Kailash và đã thông báo trong đợt Sana’a. Không nhận người dùng đã nghe duyệt mẫu Yves mới. Mã giọng còn lại theo bảng đã chọn.

Năm giọng EN/ES/FR/PT/FI giữ tốc độ nền 0,98×, không thêm hệ số tăng tốc để ép thời lượng. Khi cần, biên tập lời hoặc phân bố khoảng nghỉ ở chỗ nghỉ sẵn có. Mười hai giọng khác căn tốc độ theo từng phần và giữ cao độ. VOICE_PROFILES_LOCKED.json, MODEL_FINGERPRINTS.json và VOICE_REFERENCE_INDEX.json ghi mã, model, dấu kiểm tra và bản ghi tham chiếu để dùng tiếp.

Mã backend Melo-Viet-Studio được ghim phiên bản; không nhận đã chạy giao diện Windows trên máy Linux. Một số model Bắc Âu không có nhãn giới tính được xác minh độc lập trong danh mục; giữ đúng mã đã chọn và ghi rõ trong hồ sơ, không coi yêu cầu giọng nam là kết quả kiểm định giới tính. Dịch máy được rà số liệu, các dữ kiện trọng yếu, tên và thuật ngữ kiến trúc; Việt và Hindi được viết chuyển ngữ riêng. Chưa có biên tập viên bản ngữ độc lập nghe duyệt toàn bộ mười bảy bản.

KIỂM TRA CUỐI
VOICE_QA.json ghi mã kiểm tra MP3 và số khung mẫu sau giải mã toàn bộ. Mỗi bản phải có đúng sáu mươi hai triệu bốn trăm chín mươi sáu nghìn khung mẫu ở bốn mươi tám kilohertz, tức một nghìn ba trăm linh hai giây. PRODUCTION_QA.json ghi kiểm tra prompt, timeline và mốc lời dẫn. Việc giải mã và đối chiếu văn bản đầu vào không thay cho nghe duyệt bản ngữ.

Gói này có kịch bản, prompt và audio. Không bao gồm MP4 hoặc thumbnail đã tạo.
