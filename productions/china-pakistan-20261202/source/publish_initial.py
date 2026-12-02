import hashlib,json,shutil,subprocess,wave,zipfile
from pathlib import Path
R=Path(__file__).parent;D=R/'delivery';D.mkdir(exist_ok=True)
manifest=json.loads((R/'EN_MASTER_TRANSFER.json').read_text());audio=D/manifest['filename']
with audio.open('wb') as out:
 for p in manifest['parts']:
  b=(R/'master-parts'/p['name']).read_bytes();assert len(b)==p['bytes'] and hashlib.sha256(b).hexdigest()==p['sha256'];out.write(b)
assert audio.stat().st_size==manifest['bytes'] and hashlib.sha256(audio.read_bytes()).hexdigest()==manifest['sha256']
ffmpeg=shutil.which('ffmpeg') or __import__('imageio_ffmpeg').get_ffmpeg_exe()
decoded=R/'english_decode_check.wav';subprocess.run([ffmpeg,'-v','error','-nostdin','-y','-i',str(audio),'-ar','48000','-ac','1','-c:a','pcm_s16le',str(decoded)],check=True)
with wave.open(str(decoded)) as w:assert w.getnframes()==59616000 and w.getframerate()==48000
decoded.unlink()
subprocess.run(['python',str(R/'build_documents.py')],check=True)
qa=json.loads((D/'DOCUMENT_QA.json').read_text());qa.update(english_audio_seconds=1242,english_audio_frames_48000=59616000,english_mp3_sha256=manifest['sha256'],english_master_transferred_without_regeneration=True)
(D/'DOCUMENT_QA.json').write_text(json.dumps(qa,ensure_ascii=False,indent=2))
state=dict(stage='documents_and_english_ready',target_seconds=1242,voices_completed=['en'],voices_requested=17,foreign_translations='editorial_drafts_in_progress',voice_profile_id='user-17voices-098-20261202')
(D/'RELEASE_STATE.json').write_text(json.dumps(state,indent=2))
with zipfile.ZipFile(D/'KARAKORAM_TAI_LIEU_20m42s.zip','w',zipfile.ZIP_DEFLATED) as z:
 for f in D.rglob('*'):
  if f.is_file() and f.suffix not in ['.wav','.mp3','.zip']:z.write(f,str(f.relative_to(D)))
files=[p for p in D.iterdir() if p.is_file() and p.suffix in ['.mp3','.txt','.json','.srt','.zip']]+list((D/'VIDEO_PROMPTS').glob('*.txt'))
for p in files:
 subprocess.run(['gh','release','upload','china-pakistan-20m42s-20261202',str(p),'--repo','seotro95/seotro','--clobber'],check=True)
 print('INITIAL_ASSET_PUBLISHED',p.name,flush=True)
print('INITIAL_ENGLISH_AND_DOCUMENTS_COMPLETE',flush=True)
