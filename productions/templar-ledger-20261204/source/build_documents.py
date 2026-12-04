import collections,csv,json,re,shutil,zipfile
from pathlib import Path
R=Path(__file__).parent;D=R/'delivery';P=D/'VIDEO_PROMPTS';P.mkdir(parents=True,exist_ok=True);M=json.loads((R/'MASTER_EN.json').read_text());T=json.loads((R/'EN_TIMELINE.json').read_text());rows=T['paragraphs'];TARGET=1332

def dump(p,j):p.write_text(json.dumps(j,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def stamp(s):
 n=round(s*1000);return f'{n//3600000:02}:{n//60000%60:02}:{n//1000%60:02},{n%1000:03}'
def clock(s):return f'{int(s)//60:02}:{int(s)%60:02}'
def norm(t):return ''.join(c.casefold() for c in t if c.isalnum())
script='\n\n'.join(r['text'] for r in rows)+'\n';assert not re.search(r'\d',script)
assert norm(script)==norm(''.join(w['text'] for r in rows for w in r['words']))
(D/'KICH_BAN_EN_22m12s.txt').write_text(script,encoding='utf-8')
timed=[]
for sec in M['sections']:
 group=[r for r in rows if r['section']==sec['id']];timed.append(f"PHẦN {sec['id']:02} | {clock(group[0]['start'])} | {sec['title']}");timed.extend(f"[{stamp(r['start'])}–{stamp(r['end'])}] {r['text']}" for r in group)
(D/'KICH_BAN_EN_CO_MOC.txt').write_text('\n\n'.join(timed)+'\n',encoding='utf-8')
cues=[]
for r in rows:
 words=r['words'];a=0
 while a<len(words):
  b=a+1
  while b<len(words) and words[b-1]['end']-words[a]['start']<5.2:b+=1
  if len(words)-b<3:b=len(words)
  text=' '.join(w['text'] for w in words[a:b]);start=words[a]['start'];end=min(r['end'],max(words[b-1]['end'],start+3))
  if end-start>10:
   while b>a+1 and words[b-1]['end']-start>9.5:b-=1
   text=' '.join(w['text'] for w in words[a:b]);end=max(words[b-1]['end'],start+3)
  if end-start<3 and cues and cues[-1]['paragraph_id']==r['id'] and end-cues[-1]['start']<=10:
   prev=cues.pop();start=prev['start'];text=prev['text']+' '+text
  cues.append(dict(id=len(cues)+1,start=start,end=end,text=text,paragraph_id=r['id']));a=b
assert all(3-1e-6<=c['end']-c['start']<=10+1e-6 for c in cues)
assert norm(''.join(c['text'] for c in cues))==norm(script)
assert all(cues[i]['end']<=cues[i+1]['start']+.02 for i in range(len(cues)-1))
(D/'TEMPLAR_LEDGER_My_Tieng_Anh.srt').write_text('\n\n'.join(f"{c['id']}\n{stamp(c['start'])} --> {stamp(c['end'])}\n{c['text']}" for c in cues)+'\n',encoding='utf-8')
(D/'KICH_BAN_EN_THEO_NHIP_3_10S.txt').write_text('\n\n'.join(f"{c['id']:03}. [{stamp(c['start'])}–{stamp(c['end'])}] {c['text']}" for c in cues)+'\n',encoding='utf-8')
dump(D/'EN_TIMELINE.json',T);dump(D/'EN_READING_BLOCKS.json',cues)
scenes=[]
for line in (R/'scene_plan.txt').read_text().splitlines():
 sec,period,setting,action,camera=line.split('|');scenes.append(dict(section=int(sec),period=period,setting=setting,action=action,camera=camera))
assert len(scenes)==134
base='Create one continuous ten-second cinematic historical-documentary shot, 16:9, credible scale and materials, natural colour, coherent architecture and physically plausible camera motion. '
periods={'present_day':'Present-day illustrative view of the specified location; do not present generated scenery as an authenticated photograph or archaeological observation. ','historical_reconstruction':'Historically informed illustrative period-appropriate reconstruction, not a recorded event or authenticated portrait; respect the specified period and do not invent an exact lost building plan. ','mechanism_illustration':'Clearly interpretive mechanism or architectural illustration, not a surveyed model, verified site design or proven historical failure. '}
constraints=' Keep the scene grounded and visually legible, with all walking and working positions safe. Any people must be adults at least twenty-five years old. No children or minors anywhere, including tiny crowds, paintings, statues, reflections or background depictions. No laboratory, no white coats, no readable generated text, subtitles, labels, logos, watermarks or invented historical inscriptions. No burning city, ghosts, giants, angels, aliens, lasers, treasure discovery or invented vanished global civilization. Do not present a verified treasure fleet, a secret Templar voyage to America, a recovered hidden hoard, or alleged demon rituals as established history. No modern bank technology, fingerprinted cheques or claims that the Templars invented banking. Do not show Rosslyn Chapel as a Templar building in 1307, the later Saint-Nicolas tower in a 1307 La Rochelle reconstruction, or Tomar as the initial headquarters of the Order of Christ in 1319. Keep Templar, royal and Hospitaller roles and period clothing distinct. No graphic torture, execution, burning victims, human remains or invented authentic portraits. No burial reenactments or human remains. Respect living religious practice, fragile surfaces, permitted access and cultural privacy. No modern equipment in historical reconstructions. Do not portray an uncertain building function as proven. No music, sound effects, speech, dialogue or narration. Video không có âm thanh, không có lời nói.'
plans=[]
for i,s in enumerate(scenes,1):
 start=(i-1)*10;end=min(start+10,TARGET);mid=(start+end)/2;sec=min(10,int(mid//133)+1);assert s['section']==sec,(i,sec,s['section'])
 ids=[r['id'] for r in rows if r['start']<end and r['end']>start]
 excerpt=' '.join(w['text'] for r in rows for w in r['words'] if w['start']<end and w['end']>start)
 prompt=base+periods[s['period']]+f"Setting: {s['setting']}. Visual action: {s['action']}. Camera: {s['camera']}."+constraints
 plans.append(dict(id=i,section=sec,period=s['period'],generation_seconds=10,timeline_start=start,timeline_end=end,use_seconds=end-start,english_paragraph_ids=ids,narration_excerpt=excerpt,prompt=prompt))
for n in range(14):
 group=plans[n*10:(n+1)*10];path=P/f'PROMPT_{n+1:02}_{group[0]["id"]:03}-{group[-1]["id"]:03}.txt'
 path.write_text('\n\n'.join(f"{x['id']:03}. {x['prompt']}" for x in group)+'\n',encoding='utf-8')
dump(D/'ALL_PROMPTS.json',plans)
with (D/'TIMELINE_134_CANH.csv').open('w',encoding='utf-8-sig',newline='') as f:
 names=['id','section','period','generation_seconds','timeline_start','timeline_end','use_seconds','english_paragraph_ids','narration_excerpt'];w=csv.DictWriter(f,fieldnames=names);w.writeheader();w.writerows({k:p[k] for k in names} for p in plans)
first=rows[0]['words'];hook_end=next(w['end'] for w in first if norm(w['text'])=='opened');question_end=next(w['end'] for w in first if norm(w['text'])=='wealth');assert hook_end<=10 and question_end<=30
rehooks=[r['start'] for r in rows if r['paragraph'] in [1,3]]+[TARGET];max_rehook_gap=max(b-a for a,b in zip(rehooks,rehooks[1:]));assert max_rehook_gap<=90
qa=dict(status='passed',target_seconds=TARGET,english_words=len(script.split()),english_voice='en-US-AndrewNeural',fixed_tempo=.98,english_provider_text_complete=True,hook_question_end_seconds=hook_end,central_question_end_seconds=question_end,early_payoff_start_seconds=rows[1]['start'],annotated_rehook_max_gap_seconds=max_rehook_gap,reading_blocks=len(cues),reading_block_min_seconds=min(c['end']-c['start'] for c in cues),reading_block_max_seconds=max(c['end']-c['start'] for c in cues),prompt_count=134,txt_files=14,prompt_file_counts=[len(plans[i:i+10]) for i in range(0,134,10)],source_video_seconds_each=10,last_source_used_seconds=2,all_prompts_silent=True,children_excluded=True,laboratory_scenes=0,scene_types=dict(collections.Counter(s['period'] for s in scenes)),voices_requested=17,voices_completed=['en'],actual_video_generated=False,video_edited=False,independent_native_listening_review=False)
assert sum(p['use_seconds'] for p in plans)==TARGET and len({p['prompt'] for p in plans})==134
assert all(p['prompt'].endswith('Video không có âm thanh, không có lời nói.') for p in plans)
dump(D/'DOCUMENT_QA.json',qa)
for name in ['5_TIEU_DE_VA_THUMBNAIL.txt','PHAN_TICH_BAI_NGUON.txt','NGUON_VA_KIEM_CHUNG.txt','HUONG_DAN_DUNG.txt','VOICE_PROFILES_LOCKED.json','RESEARCH_PROPERTY_AND_TRIAL.txt','RESEARCH_ECONOMY_AND_FLEET.txt','QUY_TRINH_TIEP_TUC.txt']:
 if (R/name).exists():shutil.copyfile(R/name,D/name)
for editorial in sorted(R.glob('EDITORIAL_*.txt')):shutil.copyfile(editorial,D/editorial.name)
with zipfile.ZipFile(D/'TEMPLAR_LEDGER_14_TXT_PROMPTS.zip','w',zipfile.ZIP_DEFLATED) as z:
 for p in sorted(P.glob('*.txt')):z.write(p,p.name)
with zipfile.ZipFile(D/'TEMPLAR_LEDGER_TAI_LIEU_22m12s.zip','w',zipfile.ZIP_DEFLATED) as z:
 for p in D.rglob('*'):
  if p.is_file() and p.suffix not in ['.mp3','.wav','.zip']:z.write(p,str(p.relative_to(D)))
print('DOCUMENTS_VERIFIED',json.dumps(qa),flush=True)
