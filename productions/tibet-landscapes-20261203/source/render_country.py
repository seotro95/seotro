"""Render the exact requested voice; fixed star tempos are never silently stretched."""
import concurrent.futures,hashlib,json,os,re,sys,wave
from pathlib import Path
from build_english_audio import SAMPLE_RATE as SR, audio_frames, ffmpeg, sha256_file, verify_mp3

R=Path(__file__).parent;sys.path.insert(0,str(R/'vendor'));os.environ.setdefault('MELO_VIET_ROOT',str(R/'runtime'))
SLUG={'en':'My_Tieng_Anh','vi':'Viet_Nam_Nam_Minh','es':'Tay_Ban_Nha','fr':'Phap','ja':'Nhat_Ban','ko':'Han_Quoc','de':'Duc','it':'Y','pt':'Bo_Dao_Nha','nl':'Ha_Lan','pl':'Ba_Lan','sv':'Thuy_Dien','da':'Dan_Mach','fi':'Phan_Lan','no':'Na_Uy','cs':'Sec','hi':'An_Do'}

def secs(path):
 with wave.open(str(path)) as wav:return wav.getnframes()/wav.getframerate()

def pieces(text,limit=170):
 units=re.split(r'(?<=[.!?。！？])\s*',text);out=[]
 for unit in units:
  unit=unit.strip()
  if not unit:continue
  if len(unit)<=limit:out.append(unit);continue
  words=unit.split();part=''
  if len(words)<3:
   out.extend(unit[i:i+limit] for i in range(0,len(unit),limit));continue
  for word in words:
   if part and len(part+' '+word)>limit:out.append(part);part=''
   part=(part+' '+word).strip()
  if part:out.append(part)
 assert ''.join(c for c in ''.join(out) if c.isalnum())==''.join(c for c in text if c.isalnum())
 return out
def main(lang, edge_workers=None):
 config=json.loads((R/'PROJECT_CONFIG.json').read_text())
 profiles=json.loads((R/'VOICE_PROFILES_LOCKED.json').read_text())
 master_script=json.loads((R/'MASTER_EN.json').read_text())
 timeline=json.loads((R/'EN_TIMELINE.json').read_text())
 assert config['frames_48000']==config['target_seconds']*SR==timeline['target_seconds']*SR
 profile=next(x for x in profiles['profiles'] if x['language']==lang)
 assert lang!='en', 'Build the English master with build_english_audio.py'
 rows=json.loads((R/'translations'/f'{lang}.json').read_text())
 current=master_script['paragraphs']
 assert len(rows)==len(current)==len(timeline['paragraphs'])==40
 for row,english,timed in zip(rows,current,timeline['paragraphs']):
  assert row['id']==english['id']==timed['id'] and row['section']==english['section']==timed['section']
  assert row.get('editorial_reviewed') and row['text'].strip(), ('Unreviewed translation',lang,row['id'])
  assert row['source_sha256']==hashlib.sha256(english['text'].encode()).hexdigest(), ('Stale translation',lang,row['id'])
 out=R/'audio'/lang;out.mkdir(parents=True,exist_ok=True);D=R/'delivery';D.mkdir(exist_ok=True);raws={};edge=not profile['voice_id'].startswith(('piper:','supertonic:'))
 backend=None
 if profile['voice_id'].startswith('piper:'):import fast_backend as backend
 elif profile['voice_id'].startswith('supertonic:'):import multilingual_backend as backend
 def one(row):
  parts=[row['text']] if edge else pieces(row['text'],110 if lang in ['ja','ko'] else 170)
  files=[];words=[] if edge else None
  for i,text in enumerate(parts):
   path=out/f'raw-{row["id"]:03}-{i+1:02}.wav';meta=path.with_suffix('.json');sig=hashlib.sha256((text+'\0'+profile['voice_id']).encode()).hexdigest()
   if edge:
    from edge_transport import render
    result=render(text,profile['voice_id'],path,{'vi':'vi-VN','es':'es-ES','fr':'fr-FR','pt':'pt-PT','fi':'fi-FI'}[lang],attempts=4)
    chunk_words=json.loads(path.with_suffix('.edge.words.json').read_text());base_offset=round(sum(p['seconds'] for p in files)*1e7)
    words.extend([dict(w,offset=w['offset']+base_offset) for w in chunk_words])
   elif not(path.exists() and meta.exists() and json.loads(meta.read_text()).get('signature')==sig and json.loads(meta.read_text()).get('sha256')==sha256_file(path)):
    result=backend.handle(dict(op='render',language=profile['backend_language'],voice=profile['voice_id'],text=text,output=str(path),threads=int(os.environ.get('VOICE_THREADS','2'))))
    result.update(signature=sig,sha256=sha256_file(path),text_sha256=hashlib.sha256(text.encode()).hexdigest());meta.write_text(json.dumps(result,ensure_ascii=False,indent=2))
   files.append(dict(path=str(path),text=text,seconds=secs(path)))
  print('VOICE_RAW_PARAGRAPH',lang,row['id'],round(sum(p['seconds'] for p in files),3),flush=True)
  return row['id'],files,words
 pending=[]
 # Local model instances are used sequentially; Edge has at most two requests.
 if edge:
  with concurrent.futures.ThreadPoolExecutor(max_workers=edge_workers or (1 if lang=='fi' else 2)) as ex:
   futures={ex.submit(one,r):r['id'] for r in rows}
   for f in concurrent.futures.as_completed(futures):
    try:k,files,words=f.result();raws[k]=(files,words)
    except Exception as error:pending.append(dict(id=futures[f],error=type(error).__name__));print('VOICE_PENDING',lang,futures[f],type(error).__name__,flush=True)
 else:
  for r in rows:
   k,files,words=one(r);raws[k]=(files,words)
 if pending:
  (out/'PENDING.json').write_text(json.dumps(pending));return 75
 plans=[]
 overflows=[]
 prepared=[]
 cues=[]
 fixed=profile['fixed_tempo']
 for section in master_script['sections']:
  section_id=section['id']
  group=[r for r in rows if r['section']==section_id]
  master=[r for r in timeline['paragraphs'] if r['section']==section_id]
  assert [row['id'] for row in group]==section['paragraph_ids']==[row['id'] for row in master]
  start_frame=round(master[0]['start']*SR)
  end_frame=round(master[-1]['end']*SR)
  section_frames=end_frame-start_frame
  assert section_frames==section['target_seconds']*SR
  measured=[]
  for row,timed in zip(group,master):
   files,_=raws[row['id']]
   lst=out/'join.txt'
   lst.write_text(''.join("file '"+part['path']+"'\n" for part in files))
   joined=out/f'joined-{row["id"]:03}.wav'
   ffmpeg(['-f','concat','-safe',0,'-i',lst,'-ar',SR,'-ac',1,'-c:a','pcm_s16le',joined])
   raw_frames=audio_frames(joined)
   assert raw_frames>0, (lang,row['id'])
   target_frames=round(timed['end']*SR)-round(timed['start']*SR)
   tempo=fixed or raw_frames/(target_frames-round(.12*SR))
   stretched=out/f'stretched-{row["id"]:03}.wav'
   for _ in range(3):
    if not .55<=tempo<=1.65:
     break
    ffmpeg(['-i',joined,'-af',f'atempo={tempo:.12f}','-c:a','pcm_s16le',stretched])
    speech_frames=audio_frames(stretched)
    if fixed or speech_frames<=target_frames:
     break
    tempo*=speech_frames/(target_frames-round(.12*SR))
   else:
    tempo=None
   if tempo is None or not .55<=tempo<=1.65:
    overflows.append(dict(section=section_id,id=row['id'],target_seconds=target_frames/SR,
                          raw_seconds=raw_frames/SR,tempo=tempo,text=row['text']))
    continue
   measured.append((row,files,stretched,raw_frames,speech_frames,target_frames,tempo))
   joined.unlink()
  if len(measured)!=len(group):
   continue
  if fixed:
   speech=sum(item[4] for item in measured)
   gap=section_frames-speech
   if gap<0 or gap>len(group)*4*SR:
    overflows.append(dict(section=section_id,required_seconds=speech/SR,available_seconds=section_frames/SR,
                          gap=gap/SR,paragraphs=[dict(id=item[0]['id'],raw_seconds=item[3]/SR,
                                                     text=item[0]['text']) for item in measured]))
    continue
   pause,remainder=divmod(gap,len(group))
  cursor=start_frame
  for index,(row,files,stretched,raw_frames,speech_frames,target_frames,tempo) in enumerate(measured):
   frames=speech_frames+pause+(index<remainder) if fixed else target_frames
   assert speech_frames<=frames, (lang,row['id'],speech_frames,frames)
   dest=out/f'prepared-{row["id"]:03}.wav'
   ffmpeg(['-i',stretched,'-af',f'apad=whole_len={frames}','-c:a','pcm_s16le',dest])
   assert audio_frames(dest)==frames
   prepared.append(dest)
   start=cursor/SR
   cursor+=frames
   end=cursor/SR
   if edge:
    words=raws[row['id']][1]
    events=[dict(text=word['text'],start=start+word['offset']/1e7/tempo,
                 end=min(end,start+(word['offset']+word['duration'])/1e7/tempo)) for word in words]
    assert all(word['start']<=word['end'] for word in events),(lang,row['id'])
    cues.append(dict(start=start,end=end,text=row['text'],word_events=events))
   else:
    pos=start
    for part in files:
     length=(part['seconds']*SR/raw_frames)*speech_frames/SR
     cues.append(dict(start=pos,end=min(end,pos+length),text=part['text']))
     pos+=length
   plans.append(dict(id=row['id'],section=section_id,start=start,end=end,tempo=tempo,
                     raw_seconds=raw_frames/SR,speech_seconds=speech_frames/SR,added_pause=(frames-speech_frames)/SR,
                     source_sha256=row['source_sha256'],translated_text_sha256=hashlib.sha256(row['text'].encode()).hexdigest()))
   stretched.unlink()
  assert cursor==end_frame
 if overflows:
  (out/'PACING_REVIEW.json').write_text(
   json.dumps(dict(language=lang,fixed_tempo=fixed,review=overflows),ensure_ascii=False,indent=2),encoding='utf-8')
  print('VOICE_PACING_EDITORIAL_REVIEW_NEEDED',lang,[(item['section'],item.get('gap')) for item in overflows],flush=True)
  return 76

 assert len(plans)==40
 concat=out/'final.txt'
 concat.write_text(''.join("file '"+str(path.resolve())+"'\n" for path in prepared))
 wav=out/'full.wav'
 mp3=D/f'{config["base_name"]}_{SLUG[lang]}.mp3'
 ffmpeg(['-f','concat','-safe',0,'-i',concat,'-af','loudnorm=I=-19:TP=-2:LRA=8','-ar',SR,'-ac',1,'-c:a','pcm_s16le',wav])
 assert audio_frames(wav)==config['frames_48000']
 ffmpeg(['-i',wav,'-c:a','libmp3lame','-b:a','128k',mp3])
 verify_mp3(mp3,config['frames_48000'],out/'decode.wav')
 wav.unlink()
 for name in ['SCRIPTS','REPORTS','CAPTION_EVENTS']:
  (D/name).mkdir(exist_ok=True)
 script=D/'SCRIPTS'/f'SCRIPT_{lang}.txt'
 script.write_text('\n\n'.join(r['text'] for r in rows)+'\n',encoding='utf-8')
 report=dict(status='passed',language=lang,voice_id=profile['voice_id'],backend_language=profile['backend_language'],
             target_seconds=config['target_seconds'],frames_at_48000=config['frames_48000'],fixed_tempo=fixed,pitch_shift_applied=False,
             paragraphs=plans,filename=mp3.name,sha256=sha256_file(mp3),script_sha256=sha256_file(script),
             independent_native_listening_review=False,
             caption_method=('provider sentence metadata' if lang=='fi' else 'provider word metadata') if edge else 'measured separately synthesized phrase audio',
             source_backend_commit=profiles['source_commit'])
 (D/'REPORTS'/f'{lang}.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
 (D/'CAPTION_EVENTS'/f'{lang}.json').write_text(json.dumps(cues,ensure_ascii=False,indent=2),encoding='utf-8')
 for path in prepared:
  path.unlink()
 print('COUNTRY_VOICE_COMPLETE',lang,config['target_seconds'],profile['voice_id'],flush=True)
 return 0

if __name__=='__main__':
 sys.exit(main(sys.argv[1]))
