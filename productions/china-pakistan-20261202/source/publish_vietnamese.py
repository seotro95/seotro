import hashlib,json,subprocess,wave
from pathlib import Path
import imageio_ffmpeg
R=Path(__file__).parent;D=R/'delivery';D.mkdir(exist_ok=True);m=json.loads((R/'VI_MASTER_TRANSFER.json').read_text());p=D/m['filename']
with p.open('wb') as out:
 for row in m['parts']:
  b=(R/'master-parts'/row['name']).read_bytes();assert hashlib.sha256(b).hexdigest()==row['sha256'];out.write(b)
assert p.stat().st_size==m['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest()==m['sha256']
f=R/'verify_vi.wav';subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-y','-i',str(p),'-ar','48000','-ac','1',str(f)],check=True)
with wave.open(str(f)) as w:assert w.getnframes()==59616000
f.unlink()
for x in [p,R/'SCRIPT_vi.txt',R/'REPORT_vi.json']:
 subprocess.run(['gh','release','upload','china-pakistan-20m42s-20261202',str(x),'--repo','seotro95/seotro','--clobber'],check=True)
print('VIETNAMESE_VERIFIED_AND_PUBLISHED')
