import hashlib,json,subprocess,wave,zipfile,shutil
from pathlib import Path
import imageio_ffmpeg
R=Path(__file__).parent;D=R/'delivery';D.mkdir(exist_ok=True);m=json.loads((R/'EN_MASTER_TRANSFER.json').read_text());audio=D/m['filename']
with audio.open('wb') as out:
 for x in m['parts']:
  b=(R/'master-parts'/x['name']).read_bytes();assert len(b)==x['bytes'] and hashlib.sha256(b).hexdigest()==x['sha256'];out.write(b)
assert audio.stat().st_size==m['bytes'] and hashlib.sha256(audio.read_bytes()).hexdigest()==m['sha256']
wav=D/'decode_en.wav';subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-y','-i',str(audio),'-ar','48000','-ac','1','-c:a','pcm_s16le',str(wav)],check=True)
with wave.open(str(wav)) as w:assert w.getnframes()==62496000 and w.getframerate()==48000
wav.unlink();subprocess.run(['python',str(R/'build_documents.py')],check=True)
state=dict(stage='english_and_documents_ready',target_seconds=1302,voices_requested=17,voices_completed=['en'],translations_in_progress=True,english_fixed_tempo=.98,english_sha256=m['sha256'],english_master_transferred_without_regeneration=True)
(D/'RELEASE_STATE.json').write_text(json.dumps(state,ensure_ascii=False,indent=2))
for f in [p for p in D.iterdir() if p.is_file() and p.suffix in ['.mp3','.txt','.json','.srt','.zip']]+list((D/'VIDEO_PROMPTS').glob('*.txt')):
 subprocess.run(['gh','release','upload','mountain-stone-21m42s-20261203',str(f),'--repo','seotro95/seotro','--clobber'],check=True);print('PUBLISHED_INITIAL',f.name,flush=True)
print('INITIAL_ENGLISH_AND_DOCUMENTS_VERIFIED',flush=True)
