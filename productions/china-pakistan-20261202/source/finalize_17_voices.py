import hashlib,json,subprocess,wave,zipfile,shutil,os
from pathlib import Path
import imageio_ffmpeg
R=Path(__file__).parent;D=R/'final_delivery';D.mkdir(exist_ok=True)
profile=json.loads((R/'VOICE_PROFILES_LOCKED.json').read_text());slugs={'en':'My_Tieng_Anh','vi':'Viet_Nam_Nam_Minh','es':'Tay_Ban_Nha','fr':'Phap','ja':'Nhat_Ban','ko':'Han_Quoc','de':'Duc','it':'Y','pt':'Bo_Dao_Nha','nl':'Ha_Lan','pl':'Ba_Lan','sv':'Thuy_Dien','da':'Dan_Mach','fi':'Phan_Lan','no':'Na_Uy','cs':'Sec','hi':'An_Do'}
tag='china-pakistan-20m42s-20261202';base='https://github.com/seotro95/seotro/releases/download/'+tag+'/'
def download(name):
 subprocess.run(['gh','release','download',tag,'--repo','seotro95/seotro','--pattern',name,'--dir',str(D),'--clobber'],check=True)
 return D/name
def upload(p):subprocess.run(['gh','release','upload',tag,str(p),'--repo','seotro95/seotro','--clobber'],check=True)
reports=[];links=['BỘ 17 VOICE — CHINA–PAKISTAN / KARAKORAM','Tất cả dài 20 phút 42 giây. Phần Lan dùng Harri Piper thay Harri Neural; 16 giọng còn lại giữ nguyên.','']
for p in profile['profiles']:
 l=p['language'];name='KARAKORAM_'+slugs[l]+'.mp3';f=download(name);sha=hashlib.sha256(f.read_bytes()).hexdigest()
 if l=='en':
  m=json.loads((R/'EN_MASTER_TRANSFER.json').read_text());assert sha==m['sha256'];native_tempo=.98
 elif l=='vi':
  q=json.loads(download('REPORT_vi.json').read_text());assert q['voice_id']==p['voice_id'] and q['sha256']==sha;native_tempo=None
 else:
  q=json.loads(download('QA_'+l+'.json').read_text());assert q['status']=='passed' and q['voice_id']==p['voice_id'] and q['sha256']==sha and q['pitch_shift_applied'] is False
  assert q['fixed_tempo']==p['fixed_tempo']
  assert len(q['paragraphs'])==40 and all(.55<=r['tempo']<=1.65 for r in q['paragraphs'])
  if p['fixed_tempo']:assert all(r['tempo']==.98 for r in q['paragraphs'])
  native_tempo=q['fixed_tempo'];download('SCRIPT_'+l+'.txt')
 wav=D/'decode.wav';subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-y','-i',str(f),'-ar','48000','-ac','1','-c:a','pcm_s16le',str(wav)],check=True)
 with wave.open(str(wav)) as w:assert w.getnframes()==59616000 and w.getframerate()==48000 and w.getnchannels()==1
 wav.unlink();reports.append(dict(language=l,country=p['country'],voice_id=p['voice_id'],filename=name,sha256=sha,seconds=1242,frames_48000=59616000,fixed_tempo=native_tempo,pitch_shift=False,previous_voice_id=p.get('previous_voice_id'),independent_native_listening_review=False));links+= [p['country']+' — '+p['name'],base+name,''];print('FINAL_FULL_DECODE_PASSED',l,flush=True)
download('SCRIPT_vi.txt');download('KICH_BAN_EN_20m42s.txt');shutil.copyfile(D/'KICH_BAN_EN_20m42s.txt',D/'SCRIPT_en.txt')
state=dict(stage='all_17_voices_complete',target_seconds=1242,voices_completed=list(slugs),voices_requested=17,voice_profile_id=profile['profile_id'],all_17_fully_decoded=True,all_17_sample_frames_48000=59616000,independent_native_listening_review=False)
(D/'RELEASE_STATE.json').write_text(json.dumps(state,ensure_ascii=False,indent=2));(D/'QA_17_VOICES.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2));(D/'LINK_TAI_17_VOICE.txt').write_text('\n'.join(links),encoding='utf-8');shutil.copyfile(R/'VOICE_PROFILES_LOCKED.json',D/'VOICE_PROFILES_LOCKED.json');shutil.copyfile(R/'FI_PIPER_PROVENANCE.json',D/'FI_PIPER_PROVENANCE.json')
readme='ĐÃ HOÀN TẤT: 17 voice chính xác, tất cả 20:42.\nAnh Andrew; Việt Nam Nam Minh. 5 giọng Anh/Tây Ban Nha/Pháp/Bồ Đào Nha/Phần Lan giữ .98 lần tốc độ gốc, không đổi cao độ. Các giọng còn lại căn theo đoạn tiếng Anh.\nĐã giải mã trọn từng MP3 và kiểm tra 59.616.000 mẫu âm thanh đơn kênh 48 kHz.\nBản dịch được tạo bằng MADLAD và biên tập; Nhật, Hàn, Hindi được viết lại toàn bộ để sửa lỗi. Các ngôn ngữ cố định tốc độ được viết gọn tại đoạn dài. Chưa có kiểm âm độc lập bởi người bản ngữ từng nước.\nBackend từ Melo-Viet Studio 1.3.1 được chạy trên Linux; không chạy giao diện Windows. Phần Lan chuyển sang giọng nam Harri Piper (piper:fi_FI-harri-medium:0) theo phương án thay thế đã đề xuất và yêu cầu tiếp tục; 16 giọng còn lại giữ nguyên. Henri được kiểm tra qua tổng hợp âm thanh đúng ID dù thiếu trong danh mục hiện hành.\n'
(D/'DOC_TRUOC_KHI_DUNG.txt').write_text(readme,encoding='utf-8')
for name,files in [('KARAKORAM_17_VOICE_20m42s.zip',list(D.glob('*.mp3'))+[D/'LINK_TAI_17_VOICE.txt',D/'QA_17_VOICES.json',D/'VOICE_PROFILES_LOCKED.json',D/'DOC_TRUOC_KHI_DUNG.txt',D/'FI_PIPER_PROVENANCE.json']),('KARAKORAM_17_KICH_BAN_VA_QA.zip',list(D.glob('SCRIPT_*.txt'))+[D/'QA_17_VOICES.json',D/'RELEASE_STATE.json',D/'VOICE_PROFILES_LOCKED.json',D/'DOC_TRUOC_KHI_DUNG.txt',D/'FI_PIPER_PROVENANCE.json'])]:
 with zipfile.ZipFile(D/name,'w',zipfile.ZIP_DEFLATED,compresslevel=3) as z:
  for f in files:z.write(f,f.name)
 with zipfile.ZipFile(D/name) as z:assert z.testzip() is None
 upload(D/name)
for name in ['RELEASE_STATE.json','QA_17_VOICES.json','LINK_TAI_17_VOICE.txt','VOICE_PROFILES_LOCKED.json','DOC_TRUOC_KHI_DUNG.txt','FI_PIPER_PROVENANCE.json']:upload(D/name)
(D/'CONTINUE_HERE.txt').write_text('COMPLETE: 17 voices, all 1242 seconds; Finnish uses Piper Harri after fallback proposal and user continuation; other16 voice IDs unchanged; each fully decoded to 59616000 mono samples at 48kHz. See QA_17_VOICES.json and VOICE_PROFILES_LOCKED.json.\nFixed en/es/fr/pt/fi tempo .98; original pitch. Remaining voices aligned by English paragraph. Japanese/Korean/Hindi fully rewritten against English. Other translations received factual/technical and pacing edits; independent native-language listening has not been performed.\nPublic release china-pakistan-20m42s-20261202. All audio, 17 scripts, profiles, checksums and download links available there. Preserve existing completed master audio and use these exact profiles for next productions.\n',encoding='utf-8')
upload(D/'CONTINUE_HERE.txt')
print('ALL_SEVENTEEN_VERIFIED_PUBLISHED',flush=True)
