import json,hashlib,sys,subprocess,shutil
from pathlib import Path
R=Path(__file__).parent;lang=sys.argv[1];D=R/'delivery';q=json.loads((D/'REPORTS'/f'{lang}.json').read_text());assert q['status']=='passed' and q['frames_at_48000']==62496000 and q['target_seconds']==1302
p=D/q['filename'];assert hashlib.sha256(p.read_bytes()).hexdigest()==q['sha256']
for f in [p,D/'SCRIPTS'/f'SCRIPT_{lang}.txt']:
 subprocess.run(['gh','release','upload','mountain-stone-21m42s-20261203',str(f),'--repo','seotro95/seotro','--clobber'],check=True)
f=R/f'QA_{lang}.json';f.write_text(json.dumps(q,ensure_ascii=False,indent=2));subprocess.run(['gh','release','upload','mountain-stone-21m42s-20261203',str(f),'--repo','seotro95/seotro','--clobber'],check=True)
for name in ['PACING_REVIEW.json','PENDING.json']:(R/'audio'/lang/name).unlink(missing_ok=True)
print('COUNTRY_VERIFIED_PUBLISHED',lang,q['voice_id'],q['target_seconds'])
