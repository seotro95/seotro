import json,hashlib,subprocess,wave
from pathlib import Path
import imageio_ffmpeg
R=Path(__file__).parent;D=R/'delivery';D.mkdir(exist_ok=True);m=json.loads((R/'FI_MASTER_TRANSFER.json').read_text());p=D/m['filename']
with p.open('wb') as out:
 for x in m['parts']:
  b=(R/'master-parts'/x['name']).read_bytes();assert len(b)==x['bytes'] and hashlib.sha256(b).hexdigest()==x['sha256'];out.write(b)
assert p.stat().st_size==m['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest()==m['sha256']
q=json.loads((R/'QA_fi.json').read_text());assert q['voice_id']=='piper:fi_FI-harri-medium:0' and q['fixed_tempo']==.98 and q['sha256']==m['sha256']
wav=D/'fi_decode.wav';subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-y','-i',str(p),'-ar','48000','-ac','1','-c:a','pcm_s16le',str(wav)],check=True)
with wave.open(str(wav)) as w:assert w.getnframes()==59616000 and w.getframerate()==48000
wav.unlink()
for f in [p,R/'SCRIPT_fi.txt',R/'QA_fi.json',R/'FI_PIPER_PROVENANCE.json']:
 subprocess.run(['gh','release','upload','china-pakistan-20m42s-20261202',str(f),'--repo','seotro95/seotro','--clobber'],check=True)
print('FINNISH_PIPER_20M42_VERIFIED_PUBLISHED',flush=True)
