import sys,shutil,subprocess
from pathlib import Path
R=Path(__file__).parent;l=sys.argv[1]
for name in ['PACING_REVIEW.json','PENDING.json']:
 p=R/'audio'/l/name
 if p.exists():
  out=R/f'REVIEW_{l}_{name}';shutil.copyfile(p,out);subprocess.run(['gh','release','upload','mountain-stone-21m42s-20261203',str(out),'--repo','seotro95/seotro','--clobber'],check=True)
