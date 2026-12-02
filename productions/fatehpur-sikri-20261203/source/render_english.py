import concurrent.futures,json,sys
from pathlib import Path
from edge_transport import render
R=Path(__file__).parent
rows=json.loads((R/'MASTER_EN.json').read_text())['paragraphs']
def one(r):
 out=R/'audio/en/raw'/f'{r["id"]:03}.wav'
 result=render(r['text'],'en-US-AndrewNeural',out,'en-US',attempts=4)
 print('EN_RAW_DONE',r['id'],result['audio_seconds'],flush=True)
 return dict(id=r['id'],seconds=result['audio_seconds'],file=str(out))
pending=[];done=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
 fut={ex.submit(one,r):r['id'] for r in rows}
 for f in concurrent.futures.as_completed(fut):
  try:done.append(f.result())
  except Exception as error:pending.append(dict(id=fut[f],error=type(error).__name__));print('EN_PENDING',fut[f],type(error).__name__,flush=True)
(R/'EN_RAW_QA.json').write_text(json.dumps(dict(completed=sorted(done,key=lambda x:x['id']),pending=pending,native_seconds=sum(x['seconds'] for x in done),seconds_at_098=sum(x['seconds'] for x in done)/.98),indent=2))
if pending:sys.exit(75)
print('EN_ALL_RAW_COMPLETE',sum(x['seconds'] for x in done)/.98,flush=True)
