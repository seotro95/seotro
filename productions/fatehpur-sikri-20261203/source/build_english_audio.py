import hashlib,json,subprocess,wave
from pathlib import Path
R=Path(__file__).parent;A=R/'audio/en';D=R/'delivery';D.mkdir(exist_ok=True)
master=json.loads((R/'MASTER_EN.json').read_text());rows=master['paragraphs'];SR=48000
def run(args):subprocess.run(['ffmpeg','-v','error','-nostdin','-y',*map(str,args)],check=True)
def seconds(p):
 with wave.open(str(p)) as f:return f.getnframes()/f.getframerate()
records=[];prepared=[];cursor=0
for section in master['sections']:
 group=[r for r in rows if r['section']==section['id']];target=136 if section['id']<10 else 138
 stretched=[]
 for r in group:
  p=A/f'stretched-{r["id"]:03}.wav';run(['-i',A/'raw'/f'{r["id"]:03}.wav','-af','atempo=0.98','-ar',SR,'-ac',1,'-c:a','pcm_s16le',p]);stretched.append(p)
 gap=target-sum(seconds(p) for p in stretched);assert gap>=0,(section['id'],gap);assert gap/4<2.5,(section['id'],'excessive paragraph gap',gap)
 for i,(r,p) in enumerate(zip(group,stretched)):
  natural=seconds(p);duration=natural+gap/4;frames=round(duration*SR)
  if i==3:frames=round((sum([136]*9+[138]) if section['id']==10 else section['id']*136)*SR)-round(cursor*SR)
  dest=A/f'prepared-{r["id"]:03}.wav';run(['-i',p,'-af',f'apad,atrim=end_sample={frames}','-ar',SR,'-ac',1,'-c:a','pcm_s16le',dest]);prepared.append(dest)
  raw_words=json.loads((A/'raw'/f'{r["id"]:03}.edge.words.json').read_text());words=[dict(text=w['text'],start=cursor+w['offset']/1e7/.98,end=cursor+(w['offset']+w['duration'])/1e7/.98) for w in raw_words]
  end=cursor+frames/SR;records.append({**r,'start':cursor,'end':end,'native_speed_factor':.98,'speech_seconds':natural,'added_pause':frames/SR-natural,'words':words});cursor=end;p.unlink()
assert round(cursor*SR)==1362*SR
concat=A/'concat.txt';concat.write_text(''.join("file '"+str(p.resolve())+"'\n" for p in prepared))
wav=D/'FATEHPUR_SIKRI_My_Tieng_Anh.wav';mp3=D/'FATEHPUR_SIKRI_My_Tieng_Anh.mp3'
run(['-f','concat','-safe',0,'-i',concat,'-af','loudnorm=I=-19:TP=-2:LRA=8','-ar',SR,'-ac',1,'-c:a','pcm_s16le',wav])
assert seconds(wav)==1362
run(['-i',wav,'-c:a','libmp3lame','-b:a','128k',mp3])
(R/'EN_TIMELINE.json').write_text(json.dumps(dict(target_seconds=1362,tempo=.98,paragraphs=records),ensure_ascii=False,indent=2))
for p in prepared:p.unlink()
print('EN_MASTER_EXACT_22M42',1362*SR,'fixed_tempo',.98,flush=True)
