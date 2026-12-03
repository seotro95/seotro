"""Verify all published masters against current scripts before packaging. Run with native Actions token."""
import hashlib,json,subprocess,wave,zipfile,shutil,os
from pathlib import Path
import imageio_ffmpeg
R=Path(__file__).parent;D=R/'final_delivery';D.mkdir(exist_ok=True)
C=json.loads((R/'PROJECT_CONFIG.json').read_text());profile=json.loads((R/'VOICE_PROFILES_LOCKED.json').read_text());tag=C['release'];base='https://github.com/seotro95/seotro/releases/download/'+tag+'/'
slugs={'en':'My_Tieng_Anh','vi':'Viet_Nam_Nam_Minh','es':'Tay_Ban_Nha','fr':'Phap','ja':'Nhat_Ban','ko':'Han_Quoc','de':'Duc','it':'Y','pt':'Bo_Dao_Nha','nl':'Ha_Lan','pl':'Ba_Lan','sv':'Thuy_Dien','da':'Dan_Mach','fi':'Phan_Lan','no':'Na_Uy','cs':'Sec','hi':'An_Do'}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def download(name):
 subprocess.run(['gh','release','download',tag,'--repo','seotro95/seotro','--pattern',name,'--dir',str(D),'--clobber'],check=True)
 return D/name
def upload(p):subprocess.run(['gh','release','upload',tag,str(p),'--repo','seotro95/seotro','--clobber'],check=True)
assert len(profile['profiles'])==17 and {p['language'] for p in profile['profiles']}==set(slugs)
reports=[];links=['BỘ 17 VOICE — NINE STONE SITES — 21 PHÚT 42 GIÂY','Tất cả dài 1302 giây. Phần Lan dùng Harri Neural đúng bảng mã giọng hiện tại.','']
for p in profile['profiles']:
 l=p['language'];name='MOUNTAIN_STONE_'+slugs[l]+'.mp3';f=download(name);digest=sha(f)
 if l=='en':
  m=json.loads((R/'EN_MASTER_TRANSFER.json').read_text());assert digest==m['sha256'];tempo=.98
  english=download('KICH_BAN_EN_21m42s.txt');shutil.copyfile(english,D/'SCRIPT_en.txt')
 else:
  q=json.loads(download('QA_'+l+'.json').read_text());assert q['status']=='passed' and q['voice_id']==p['voice_id'] and q['sha256']==digest and q['pitch_shift_applied'] is False
  assert q['frames_at_48000']==62496000 and q['target_seconds']==1302
  assert q['language']==l and q['backend_language']==p['backend_language']
  assert q['fixed_tempo']==p['fixed_tempo'];assert len(q['paragraphs'])==40 and all(.55<=r['tempo']<=1.65 for r in q['paragraphs'])
  if p['fixed_tempo']:assert all(r['tempo']==.98 for r in q['paragraphs'])
  assert abs(q['paragraphs'][0]['start'])<1/48000 and abs(q['paragraphs'][-1]['end']-1302)<1/48000
  assert all(abs(a['end']-b['start'])<1/48000 for a,b in zip(q['paragraphs'],q['paragraphs'][1:]))
  current=json.loads((R/'reviewed-translations'/f'{l}.json').read_text());assert len(current)==40
  for row,plan in zip(current,q['paragraphs']):
   assert row['id']==plan['id'] and hashlib.sha256(row['text'].encode()).hexdigest()==plan['translated_text_sha256'],('Published voice is stale',l,row['id'])
  script=download('SCRIPT_'+l+'.txt');assert script.read_text()=='\n\n'.join(r['text'] for r in current)+'\n'
  tempo=q['fixed_tempo']
 wav=D/'decode.wav';subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-y','-i',str(f),'-ar','48000','-ac','1','-c:a','pcm_s16le',str(wav)],check=True)
 with wave.open(str(wav)) as w:assert w.getnframes()==62496000 and w.getframerate()==48000 and w.getnchannels()==1
 wav.unlink();reports.append(dict(language=l,country=p['country'],voice_id=p['voice_id'],filename=name,sha256=digest,seconds=1302,frames_48000=62496000,fixed_tempo=tempo,pitch_shift=False,independent_native_listening_review=False))
 links.extend([p['country']+' — '+p['name'],base+name,'']);print('FINAL_FULL_DECODE_PASSED',l,flush=True)
state=dict(stage='all_17_voices_complete',project='Nine stone sites',target_seconds=1302,voices_completed=list(slugs),voices_requested=17,voice_profile_id=profile['profile_id'],all_17_fully_decoded=True,all_17_sample_frames_48000=62496000,independent_native_listening_review=False,actual_video_generated=False,video_edited=False)
(D/'RELEASE_STATE.json').write_text(json.dumps(state,ensure_ascii=False,indent=2));(D/'QA_17_VOICES.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2));(D/'LINK_TAI_17_VOICE.txt').write_text('\n'.join(links),encoding='utf-8')
for f in ['VOICE_PROFILES_LOCKED.json','VOICE_PROFILES_CURRENT.json','FI_NEURAL_PROVENANCE.json']:shutil.copyfile(R/f,D/f)
readme='ĐÃ HOÀN TẤT: 17 voice, mỗi voice 21:42.\nAnh Andrew; Việt Nam Nam Minh. Năm giọng Anh/Tây Ban Nha/Pháp/Bồ Đào Nha/Phần Lan giữ tốc độ 0,98×, không đổi cao độ. Mười hai giọng khác căn theo từng đoạn tiếng Anh.\nĐã giải mã trọn từng MP3 và kiểm tra 62.496.000 mẫu âm thanh đơn kênh 48 kHz, SHA-256, mã giọng và chữ của từng đoạn so với kịch bản hiện hành. Bản dịch Nhật, Hàn, Hindi và Việt Nam được viết trực tiếp từ bản Anh. Các bản dịch còn lại dùng bản nháp MADLAD được sửa thuật ngữ, dữ kiện và độ dài. Bản giữ 0,98× được lược những câu phụ để vừa thời lượng, giữ mạch và các kết luận chính.\nChưa kiểm âm độc lập bởi người bản ngữ từng nước. Backend gốc Melo-Viet Studio chạy trên Linux; không chạy giao diện Windows. Phần Lan dùng Harri Neural đúng bảng mã của yêu cầu mới; hai mẫu ngắn và một đoạn dài đã được thử đúng mã. Các mã giọng còn lại giữ nguyên yêu cầu.\nĐây là bộ kịch bản, prompt và voice; chưa tạo hoặc dựng MP4 trong yêu cầu này.\n'
(D/'DOC_TRUOC_KHI_DUNG.txt').write_text(readme,encoding='utf-8')
(D/'CONTINUE_HERE.txt').write_text('COMPLETE: Nine stone sites, 17 voices, all 1302 seconds; 62496000 mono frames at 48kHz. Exact published audio checked against all current reviewed paragraph text hashes.\nEnglish Andrew, Vietnamese Nam Minh. Fixed en/es/fr/pt/fi tempo .98; original pitch. Other twelve align to English paragraphs. Finnish exact current user-specified fi-FI-HarriNeural. Preserve valid master audio. Original Neural request backup retained.\n131 silent ten-second scene prompts, fourteen TXT batches; final source clip uses two seconds, timeline totals1302. Adults only/no children; outdoor historical emphasis. No MP4 generated or edited. Sources, factual caveats and edit guide in document pack.\nPublic release: '+tag+'\nProfiles, model source commit and provenance saved for next episode. Independent native-language listening has not been performed.\n',encoding='utf-8')
for name,files in [('MOUNTAIN_STONE_17_VOICE_21m42s.zip',list(D.glob('*.mp3'))+[D/'LINK_TAI_17_VOICE.txt',D/'QA_17_VOICES.json',D/'VOICE_PROFILES_LOCKED.json',D/'DOC_TRUOC_KHI_DUNG.txt']),('MOUNTAIN_STONE_17_KICH_BAN_VA_QA.zip',list(D.glob('SCRIPT_*.txt'))+list(D.glob('QA_*.json'))+[D/'RELEASE_STATE.json',D/'VOICE_PROFILES_LOCKED.json',D/'DOC_TRUOC_KHI_DUNG.txt',D/'FI_NEURAL_PROVENANCE.json'])]:
 assert len(list(D.glob('*.mp3')))==17
 with zipfile.ZipFile(D/name,'w',zipfile.ZIP_DEFLATED,compresslevel=3) as z:
  for f in files:z.write(f,f.name)
 with zipfile.ZipFile(D/name) as z:assert z.testzip() is None
 upload(D/name)
# Rebuild documents with the approved profile, then update their completion snapshot.
subprocess.run(['python',str(R/'build_documents.py')],check=True)
doc=R/'delivery';q=json.loads((doc/'DOCUMENT_QA.json').read_text());q.update(voices_completed=list(slugs),all_17_fully_decoded=True);(doc/'DOCUMENT_QA.json').write_text(json.dumps(q,ensure_ascii=False,indent=2))
for f in ['RELEASE_STATE.json','QA_17_VOICES.json','LINK_TAI_17_VOICE.txt','VOICE_PROFILES_LOCKED.json','VOICE_PROFILES_CURRENT.json','DOC_TRUOC_KHI_DUNG.txt','FI_NEURAL_PROVENANCE.json','CONTINUE_HERE.txt']:upload(D/f);shutil.copyfile(D/f,doc/f)
pack=doc/'MOUNTAIN_STONE_TAI_LIEU_21m42s.zip'
with zipfile.ZipFile(pack,'w',zipfile.ZIP_DEFLATED) as z:
 for f in sorted(doc.rglob('*')):
  if f.is_file() and f.suffix.lower() not in ['.zip','.mp3','.wav']:z.write(f,str(f.relative_to(doc)))
with zipfile.ZipFile(pack) as z:assert z.testzip() is None
upload(pack);upload(doc/'DOCUMENT_QA.json')
notes='Hoàn tất bộ Nine stone sites: 17 voice riêng, mỗi voice 21:42. Anh Andrew, Việt Nam Nam Minh; Phần Lan Harri Neural theo lựa chọn người dùng. Tất cả MP3 đã giải mã trọn, kiểm tra SHA-256 và đối chiếu kịch bản từng đoạn.\n\nKịch bản Anh mới, phụ đề SRT, 131 prompt cảnh im lặng chia 14 TXT (10 prompt/tệp, tệp cuối1), tài liệu kiểm chứng, 5 tiêu đề và5 prompt thumbnail. Toàn bộ cảnh loại trừ trẻ em.\n\nChưa có MP4 dựng hoàn chỉnh trong bộ này. Chưa kiểm âm độc lập bởi người bản ngữ từng nước.\n'
p=D/'RELEASE_NOTES.txt';p.write_text(notes);subprocess.run(['gh','release','edit',tag,'--repo','seotro95/seotro','--title','Nine stone sites — 21:42 — đủ 17 voice và bộ prompt','--notes-file',str(p)],check=True)
print('ALL_SEVENTEEN_VERIFIED_PUBLISHED',flush=True)
