import collections,csv,itertools,json,re,shutil,zipfile
from pathlib import Path
R = Path(__file__).parent
D = R / 'delivery'
P = D / 'VIDEO_PROMPTS'
P.mkdir(parents=True, exist_ok=True)
config = json.loads((R / 'PROJECT_CONFIG.json').read_text())
M = json.loads((R / 'MASTER_EN.json').read_text())
T = json.loads((R / 'EN_TIMELINE.json').read_text())
rows = T['paragraphs']
TARGET = config['target_seconds']
basename = config['base_name']
prompt_count = config['prompt_count']
prompt_files = config['prompt_txt_count']
minutes, seconds = divmod(TARGET, 60)
suffix = f'{minutes}m{seconds:02}s'
chapter_ends = list(itertools.accumulate(section['target_seconds'] for section in M['sections']))
assert chapter_ends[-1] == T['target_seconds'] == TARGET
assert prompt_count == (TARGET + 9) // 10 and prompt_files == (prompt_count + 9) // 10

def dump(p,j):p.write_text(json.dumps(j,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def stamp(s):
 n=round(s*1000);return f'{n//3600000:02}:{n//60000%60:02}:{n//1000%60:02},{n%1000:03}'
def clock(s):return f'{int(s)//60:02}:{int(s)%60:02}'
def norm(t):return ''.join(c.casefold() for c in t if c.isalnum())
script='\n\n'.join(r['text'] for r in rows)+'\n';assert not re.search(r'\d',script)
assert norm(script)==norm(''.join(w['text'] for r in rows for w in r['words']))
(D/f'KICH_BAN_EN_{suffix}.txt').write_text(script,encoding='utf-8')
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
(D/f'{basename}_My_Tieng_Anh.srt').write_text('\n\n'.join(f"{c['id']}\n{stamp(c['start'])} --> {stamp(c['end'])}\n{c['text']}" for c in cues)+'\n',encoding='utf-8')
(D/'KICH_BAN_EN_THEO_NHIP_3_10S.txt').write_text('\n\n'.join(f"{c['id']:03}. [{stamp(c['start'])}–{stamp(c['end'])}] {c['text']}" for c in cues)+'\n',encoding='utf-8')
dump(D/'EN_TIMELINE.json',T);dump(D/'EN_READING_BLOCKS.json',cues)
scenes=[]
for line in (R/'scene_plan.txt').read_text().splitlines():
 sec,period,setting,action,camera=line.split('|');scenes.append(dict(section=int(sec),period=period,setting=setting,action=action,camera=camera))
assert len(scenes) == prompt_count
base='Create one continuous ten-second cinematic historical-documentary shot, 16:9, credible scale and materials, natural colour, coherent architecture and physically plausible camera motion. '
periods={'present_day':'Present-day illustrative view of the specified location; do not present generated scenery as an authenticated photograph or archaeological observation. ','historical_reconstruction':'Historically informed illustrative period-appropriate reconstruction, not a recorded event or authenticated portrait; respect the specified period and do not invent an exact lost building plan. ','mechanism_illustration':'Clearly interpretive mechanism or architectural illustration, not a surveyed model, verified site design or proven historical failure. '}
silent_footer = 'Video không có âm thanh, không có lời nói.'
constraints = (
    ' Keep people in stable positions on authorized routes, with credible lighting, access protection and period-appropriate equipment. '
    'Any people must be adults at least twenty-five years old. No children or minors anywhere, including in crowds, '
    'paintings, statues and reflections. No laboratory, white coats, generated readable text, subtitles, logos or watermarks. '
    'Preserve credible passage widths, hand-cut surfaces, bedrock and the distinction between natural caves and excavated spaces. '
    'Respect religious practice, burial sites, fragile surfaces, culturally restricted areas and controlled access. '
    'No graphic injuries, human remains, burial reenactments, trespass, unprotected descents or invented authentic portraits. '
    'Do not depict an unverified connection, age, capacity, builder, ritual, original purpose or lost civilization as established. '
    'No music, sound effects, speech, dialogue or narration. ' + silent_footer
)
plans=[]
for i,s in enumerate(scenes,1):
 start=(i-1)*10;end=min(start+10,TARGET);mid=(start+end)/2;sec=next(n for n, boundary in enumerate(chapter_ends, 1) if mid < boundary);assert s['section']==sec,(i,sec,s['section'])
 ids=[r['id'] for r in rows if r['start']<end and r['end']>start]
 excerpt=' '.join(w['text'] for r in rows for w in r['words'] if w['start']<end and w['end']>start)
 prompt=base+periods[s['period']]+f"Setting: {s['setting']}. Visual action: {s['action']}. Camera: {s['camera']}."+constraints
 plans.append(dict(id=i,section=sec,period=s['period'],generation_seconds=10,timeline_start=start,timeline_end=end,use_seconds=end-start,english_paragraph_ids=ids,narration_excerpt=excerpt,prompt=prompt))
prompt_paths = []
for n in range(prompt_files):
 group=plans[n*10:(n+1)*10];path=P/f'PROMPT_{n+1:02}_{group[0]["id"]:03}-{group[-1]["id"]:03}.txt'
 prompt_paths.append(path)
 path.write_text('\n\n'.join(f"{x['id']:03}. {x['prompt']}" for x in group)+'\n',encoding='utf-8')
dump(D/'ALL_PROMPTS.json',plans)
with (D/f'TIMELINE_{prompt_count}_CANH.csv').open('w',encoding='utf-8-sig',newline='') as f:
 names=['id','section','period','generation_seconds','timeline_start','timeline_end','use_seconds','english_paragraph_ids','narration_excerpt'];w=csv.DictWriter(f,fieldnames=names);w.writeheader();w.writerows({k:p[k] for k in names} for p in plans)
def question_end(ordinal):
    first = rows[0]
    marks = [match.start() for match in re.finditer(r'\?', first['text'])]
    assert 1 <= ordinal <= len(marks), 'Missing configured question in paragraph one'
    question_length = len(norm(first['text'][:marks[ordinal - 1]]))
    consumed = 0
    for word in first['words']:
        consumed += len(norm(word['text']))
        if consumed >= question_length:
            return word['end']
    raise AssertionError('Provider timing does not reach the configured question')


hook_end = question_end(config['hook_question_ordinal'])
central_end = question_end(config['central_question_ordinal'])
assert hook_end <= 10 and hook_end <= central_end <= 30, (hook_end, central_end)
early_payoff_start = rows[1]['start']
assert early_payoff_start <= 120, early_payoff_start
rehooks = [r['start'] for r in rows if r['rehook']] + [TARGET]
max_rehook_gap = max(b - a for a, b in zip(rehooks, rehooks[1:]))
assert max_rehook_gap <= 90, max_rehook_gap
qa = dict(
    status='passed', target_seconds=TARGET, english_words=len(script.split()),
    english_voice=M['voice'], fixed_tempo=M['fixed_tempo'], english_provider_text_complete=True,
    hook_question_end_seconds=hook_end, central_question_end_seconds=central_end,
    early_payoff_start_seconds=early_payoff_start, annotated_rehook_max_gap_seconds=max_rehook_gap,
    reading_blocks=len(cues), reading_block_min_seconds=min(c['end'] - c['start'] for c in cues),
    reading_block_max_seconds=max(c['end'] - c['start'] for c in cues),
    prompt_count=prompt_count, txt_files=prompt_files,
    prompt_file_counts=[len(plans[i:i + 10]) for i in range(0, prompt_count, 10)],
    source_video_seconds_each=10, last_source_used_seconds=plans[-1]['use_seconds'],
    all_prompts_silent=True, children_excluded=True, laboratory_scenes=0,
    scene_types=dict(collections.Counter(s['period'] for s in scenes)),
    voices_requested=config['voice_count_requested'], voices_completed=['en'],
    actual_video_generated=False, video_edited=False, independent_native_listening_review=False,
)
assert sum(p['use_seconds'] for p in plans) == TARGET
assert len({p['prompt'] for p in plans}) == prompt_count
assert all(p['prompt'].endswith(silent_footer) for p in plans)
dump(D/'DOCUMENT_QA.json',qa)
for name in ['5_TIEU_DE_VA_THUMBNAIL.txt','PHAN_TICH_BAI_NGUON.txt','NGUON_VA_KIEM_CHUNG.txt','HUONG_DAN_DUNG.txt','VOICE_PROFILES_LOCKED.json','QUY_TRINH_TIEP_TUC.txt']:
 if (R/name).exists():shutil.copyfile(R/name,D/name)
for pattern in ('EDITORIAL_*.txt', 'RESEARCH_*.txt', 'SOURCES_*.json'):
    for path in sorted(R.glob(pattern)):
        if path.is_file():
            shutil.copyfile(path, D / path.name)
with zipfile.ZipFile(D/f'{basename}_{prompt_files}_TXT_PROMPTS.zip','w',zipfile.ZIP_DEFLATED) as z:
 for p in prompt_paths:z.write(p,p.name)
with zipfile.ZipFile(D/f'{basename}_TAI_LIEU_{suffix}.zip','w',zipfile.ZIP_DEFLATED) as z:
 for p in D.rglob('*'):
  if p.is_file() and p.suffix not in ['.mp3','.wav','.zip']:z.write(p,str(p.relative_to(D)))
print('DOCUMENTS_VERIFIED',json.dumps(qa),flush=True)
