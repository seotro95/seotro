import hashlib,json,urllib.request
from pathlib import Path
R=Path(__file__).parent;meta=json.loads((R/'MADLAD_REMOTE.json').read_text());repo='cstr/madlad400-3b-ct2-int8';rev=meta['sha'];D=R/'runtime/madlad';D.mkdir(parents=True,exist_ok=True)
names=['model.bin','config.json','shared_vocabulary.json','shared_vocabulary.txt','spiece.model','tokenizer.json','added_tokens.json','tokenizer_config.json','special_tokens_map.json']
have={x['rfilename'] for x in meta['siblings']};records=[]
for name in names:
 if name not in have:continue
 out=D/name
 if not out.exists():
  with urllib.request.urlopen(f'https://huggingface.co/{repo}/resolve/{rev}/{name}',timeout=120) as src,out.with_suffix(out.suffix+'.partial').open('wb') as dst:
   while b:=src.read(1024*1024):dst.write(b)
  out.with_suffix(out.suffix+'.partial').replace(out)
 records.append(dict(name=name,bytes=out.stat().st_size,sha256=hashlib.file_digest(out.open('rb'),'sha256').hexdigest()))
 print('MADLAD_FILE_READY',name,out.stat().st_size,flush=True)
(R/'MADLAD_MODEL_LOCK.json').write_text(json.dumps(dict(repository=repo,revision=rev,license=meta.get('cardData',{}).get('license'),files=records),indent=2))
