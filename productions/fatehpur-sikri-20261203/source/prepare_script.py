import json,re,hashlib
from pathlib import Path
R=Path(__file__).parent
s=(R/'SCRIPT_EN_DRAFT.txt').read_text()
sections=[];rows=[]
for i,part in enumerate(s.split('# ')[1:],1):
 title,body=part.split('\n',1);paras=[p.strip() for p in body.split('\n\n') if p.strip()]
 assert len(paras)==4
 ids=[]
 for j,p in enumerate(paras,1):
  assert len(p)<1200 and not re.search(r'\d',p)
  row=dict(id=len(rows)+1,section=i,paragraph=j,text=p,rehook=j in [1,3],caveat_beat=j==4,scene='Imagine' in p or 'Picture' in p)
  rows.append(row);ids.append(row['id'])
 sections.append(dict(id=i,title=title.split('|',1)[1].strip(),paragraph_ids=ids))
(R/'MASTER_EN.json').write_text(json.dumps(dict(target_seconds=1362,voice='en-US-AndrewNeural',fixed_tempo=.98,sections=sections,paragraphs=rows),ensure_ascii=False,indent=2))
print('SCRIPT_PARAGRAPHS',len(rows),'WORDS',sum(len(r['text'].split()) for r in rows))
