import pathlib,json,hashlib,wave,subprocess
import imageio_ffmpeg
R=pathlib.Path(__file__).parent;D=R/'delivery';D.mkdir(exist_ok=True);C=json.load(open(R/'PROJECT_CONFIG.json'));m=json.load(open(R/'FI_MASTER_TRANSFER.json'));q=json.load(open(R/'QA_fi.json'));a=D/m['filename']
with a.open('wb') as out:
 for x in m['parts']:
  b=(R/'master-parts'/x['name']).read_bytes();assert len(b)==x['bytes'] and hashlib.sha256(b).hexdigest()==x['sha256'];out.write(b)
assert a.stat().st_size==m['bytes'] and hashlib.sha256(a.read_bytes()).hexdigest()==m['sha256']==q['sha256']
assert q['voice_id']=='fi-FI-HarriNeural' and q['fixed_tempo']==.98 and q['frames_at_48000']==62496000
rows=json.load(open(R/'reviewed-translations/fi.json'));assert len(rows)==40 and all(hashlib.sha256(x['text'].encode()).hexdigest()==y['translated_text_sha256'] for x,y in zip(rows,q['paragraphs']))
w=D/'decode_fi.wav';subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-y','-i',str(a),'-ar','48000','-ac','1','-c:a','pcm_s16le',str(w)],check=True)
with wave.open(str(w)) as f:assert f.getnframes()==62496000 and f.getframerate()==48000 and f.getnchannels()==1
w.unlink()
for p in [a,R/'SCRIPT_fi.txt',R/'QA_fi.json']:
 subprocess.run(['gh','release','upload',C['release'],str(p),'--repo','seotro95/seotro','--clobber'],check=True)
print('EXACT_FINNISH_NEURAL_MASTER_PUBLISHED',flush=True)
