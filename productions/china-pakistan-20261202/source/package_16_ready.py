import hashlib,json,subprocess,wave,zipfile
from pathlib import Path
import imageio_ffmpeg
R=Path(__file__).parent;D=R/'ready16';D.mkdir(exist_ok=True);P=json.loads((R/'VOICE_PROFILES_LOCKED.json').read_text());profiles=[p for p in P['profiles'] if p['language']!='fi'];assert len(profiles)==16
slugs={'en':'My_Tieng_Anh','vi':'Viet_Nam_Nam_Minh','es':'Tay_Ban_Nha','fr':'Phap','ja':'Nhat_Ban','ko':'Han_Quoc','de':'Duc','it':'Y','pt':'Bo_Dao_Nha','nl':'Ha_Lan','pl':'Ba_Lan','sv':'Thuy_Dien','da':'Dan_Mach','no':'Na_Uy','cs':'Sec','hi':'An_Do'};tag='china-pakistan-20m42s-20261202';base='https://github.com/seotro95/seotro/releases/download/'+tag+'/'
def dl(name):
 subprocess.run(['gh','release','download',tag,'--repo','seotro95/seotro','--pattern',name,'--dir',str(D),'--clobber'],check=True);return D/name
def up(f):subprocess.run(['gh','release','upload',tag,str(f),'--repo','seotro95/seotro','--clobber'],check=True)
qa=[];links=['16 BẢN ĐÃ HOÀN TẤT — mỗi bản 20:42.','Còn thiếu Phần Lan: Harri Neural bị dịch vụ ngắt kết nối. Không thay giọng khi chưa có lựa chọn của người dùng.','']
for p in profiles:
 l=p['language'];name='KARAKORAM_'+slugs[l]+'.mp3';f=dl(name);digest=hashlib.sha256(f.read_bytes()).hexdigest()
 if l=='en':assert digest==json.loads((R/'EN_MASTER_TRANSFER.json').read_text())['sha256']
 else:
  q=json.loads(dl('REPORT_vi.json' if l=='vi' else 'QA_'+l+'.json').read_text());assert q['status']=='passed' and q['sha256']==digest and q['voice_id']==p['voice_id'] and q['target_seconds']==1242
  if p['fixed_tempo']:assert q['fixed_tempo']==.98 and all(x['tempo']==.98 for x in q['paragraphs'])
 w=D/'decode.wav';subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-y','-i',str(f),'-ar','48000','-ac','1','-c:a','pcm_s16le',str(w)],check=True)
 with wave.open(str(w)) as a:assert a.getnframes()==59616000 and a.getframerate()==48000
 w.unlink();qa.append(dict(language=l,country=p['country'],voice_id=p['voice_id'],filename=name,sha256=digest,seconds=1242,frames_48000=59616000));links +=[p['country']+' — '+p['name'],base+name,''];print('READY16_DECODE_VERIFIED',l,flush=True)
state=dict(stage='sixteen_voices_verified_one_provider_blocked',target_seconds=1242,voices_requested=17,voices_completed=[p['language'] for p in profiles],voices_pending=['fi'],pending_reason='Harri Neural synthesis repeatedly closes WebSocket before audio; exact-ID probes partially succeed but complete script cannot be synthesized reliably. Alternative voice awaits user preference.',independent_native_listening_review=False)
(D/'RELEASE_STATE.json').write_text(json.dumps(state,ensure_ascii=False,indent=2));(D/'QA_16_VOICES.json').write_text(json.dumps(qa,ensure_ascii=False,indent=2));(D/'LINK_TAI_16_VOICE.txt').write_text('\n'.join(links),encoding='utf-8')
zpath=D/'KARAKORAM_16_VOICE_DA_XONG_20m42s.zip'
with zipfile.ZipFile(zpath,'w',zipfile.ZIP_DEFLATED,compresslevel=3) as z:
 for f in list(D.glob('*.mp3'))+[D/'QA_16_VOICES.json',D/'LINK_TAI_16_VOICE.txt',D/'RELEASE_STATE.json']:z.write(f,f.name)
with zipfile.ZipFile(zpath) as z:assert z.testzip() is None
for f in [zpath,D/'QA_16_VOICES.json',D/'LINK_TAI_16_VOICE.txt',D/'RELEASE_STATE.json']:up(f)
print('SIXTEEN_READY_AUDIO_PACKAGE_PUBLISHED',flush=True)
