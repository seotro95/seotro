import json,hashlib,sys,subprocess
from pathlib import Path
R=Path(__file__).parent;lang=sys.argv[1];D=R/'delivery';r=json.loads((D/'REPORTS'/f'{lang}.json').read_text());assert r['status']=='passed' and r['frames_at_48000']==59616000
p=D/r['filename'];assert hashlib.sha256(p.read_bytes()).hexdigest()==r['sha256']
for f in [p,D/'SCRIPTS'/f'SCRIPT_{lang}.txt']:
 subprocess.run(['gh','release','upload','china-pakistan-20m42s-20261202',str(f),'--repo','seotro95/seotro','--clobber'],check=True)
q=R/f'QA_{lang}.json';q.write_text(json.dumps(r,ensure_ascii=False,indent=2));subprocess.run(['gh','release','upload','china-pakistan-20m42s-20261202',str(q),'--repo','seotro95/seotro','--clobber'],check=True)
print('VERIFIED_COUNTRY_PUBLISHED',lang,p.name)
