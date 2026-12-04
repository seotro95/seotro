from pathlib import Path
import json,subprocess,hashlib,zipfile,os
R=Path(__file__).resolve().parent;repo='seotro95/seotro';tag='ocean-networks-20m42s-20261204';assets=R/'assets';assets.mkdir(exist_ok=True)
inv=json.loads((R/'READY.json').read_text());assert len(inv['voices'])==17
for rec in inv['files']:
 p=R/rec['path'];assert p.stat().st_size==rec['bytes'],(rec['path'],p.stat().st_size,rec['bytes']);assert hashlib.sha256(p.read_bytes()).hexdigest()==rec['sha256'],rec['path']
for fname,folder,compression in [('OCEAN_Kich_Ban_Prompt_20m42s.zip','documents',zipfile.ZIP_DEFLATED),('OCEAN_17_Voice_20m42s.zip','voices',zipfile.ZIP_STORED)]:
 with zipfile.ZipFile(assets/fname,'w',compression=compression) as z:
  for p in sorted((R/folder).rglob('*')):
   if p.is_file():z.write(p,p.relative_to(R/folder))
 with zipfile.ZipFile(assets/fname) as z:assert z.testzip() is None
for name in ['5_TIEU_DE_5_PROMPT_THUMBNAIL.txt','VOICE_PROFILES_LOCKED.json','DANH_SACH_TAI_VOICE.txt']:
 (assets/name).write_bytes((R/'documents'/name).read_bytes())
notes=R/'release_notes.txt'
notes.write_text('Mạng lưới đại dương — bản kể mới 20:42.\n\nDocuments: new English script, source analysis, five title and thumbnail pairs, verified source list, subtitles, 125 main scenes + 5 optional replacements, 13 TXT files × 10 prompts; 5 titles and 5 thumbnail prompts.\n\n17 MP3, each 20:42, decoded and checked at 59,616,000 frames / 48 kHz. Voice IDs and timing settings are recorded in the locked profiles.\n\nSilent visual prompts. Locales are secondary outputs; native review and listening are pending. No videos or thumbnails are included.\n')
view=subprocess.run(['gh','release','view',tag,'--repo',repo],capture_output=True)
if view.returncode:subprocess.run(['gh','release','create',tag,'--repo',repo,'--target',os.environ['GITHUB_SHA'],'--title','Mạng lưới đại dương — 20:42 | 17 voice + kịch bản & prompt','--notes-file',str(notes),'--latest=false'],check=True)
else:subprocess.run(['gh','release','edit',tag,'--repo',repo,'--draft=false','--latest=false','--notes-file',str(notes)],check=True)
paths=list(assets.iterdir())+sorted((R/'voices').glob('*.mp3'))
subprocess.run(['gh','release','upload',tag,'--repo',repo,*map(str,paths),'--clobber'],check=True)
print('PUBLISHED',len(paths),'assets')
