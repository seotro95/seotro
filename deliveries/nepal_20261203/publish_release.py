from pathlib import Path
import json,subprocess,hashlib,zipfile,os
R=Path(__file__).resolve().parent;repo='seotro95/seotro';tag='nepal-22m32s-20261203';assets=R/'assets';assets.mkdir(exist_ok=True)
inv=json.loads((R/'READY.json').read_text());assert len(inv['voices'])==17
for rec in inv['files']:
 p=R/rec['path'];assert p.stat().st_size==rec['bytes'],(rec['path'],p.stat().st_size,rec['bytes']);assert hashlib.sha256(p.read_bytes()).hexdigest()==rec['sha256'],rec['path']
for fname,folder,compression in [('NEPAL_Kich_Ban_Prompt_22m32s.zip','documents',zipfile.ZIP_DEFLATED),('NEPAL_17_Voice_22m32s.zip','voices',zipfile.ZIP_STORED)]:
 with zipfile.ZipFile(assets/fname,'w',compression=compression) as z:
  for p in sorted((R/folder).rglob('*')):
   if p.is_file():z.write(p,p.relative_to(R/folder))
 with zipfile.ZipFile(assets/fname) as z:assert z.testzip() is None
for name in ['5_TIEU_DE_5_PROMPT_THUMBNAIL.txt','VOICE_PROFILES_LOCKED.json','DANH_SACH_TAI_VOICE.txt']:
 (assets/name).write_bytes((R/'documents'/name).read_bytes())
notes=R/'release_notes.txt'
notes.write_text('Nepal — bản kể mới dài 22:32.\n\nTài liệu: kịch bản Anh, phân tích bài nguồn và bảng kiểm chứng, phụ đề, 136 cảnh chính + 4 cảnh thay thế, 14 TXT × 10 prompt, 5 tiêu đề và 5 prompt thumbnail.\n\n17 MP3 riêng, mỗi bản 22:32; giải mã kiểm tra đủ 64,896,000 khung mẫu ở 48 kHz. Việt Nam: Nam Minh. Pháp: Yves theo lựa chọn đã xác nhận. Năm giọng EN/ES/FR/PT/FI giữ tốc độ nền 0,98× và cao độ gốc; các bản còn lại căn theo chương. Hồ sơ giọng và liên kết tải từng bản được lưu kèm.\n\nPrompt video im lặng, không hình trẻ em; ưu tiên bối cảnh Nepal ngoài trời, lịch sử, kiến trúc và hang động. Chỉ có prompt, không có video hoặc thumbnail đã render. Bản dịch đã được rà dữ kiện trọng yếu; chưa được biên tập viên bản ngữ độc lập nghe duyệt toàn bộ.\n')
view=subprocess.run(['gh','release','view',tag,'--repo',repo],capture_output=True)
if view.returncode:subprocess.run(['gh','release','create',tag,'--repo',repo,'--target',os.environ['GITHUB_SHA'],'--title','Nepal — 22:32 | 17 voice + kịch bản & prompt','--notes-file',str(notes),'--latest=false'],check=True)
else:subprocess.run(['gh','release','edit',tag,'--repo',repo,'--draft=false','--latest=false','--notes-file',str(notes)],check=True)
paths=list(assets.iterdir())+sorted((R/'voices').glob('*.mp3'))
subprocess.run(['gh','release','upload',tag,'--repo',repo,*map(str,paths),'--clobber'],check=True)
print('PUBLISHED',len(paths),'assets')
