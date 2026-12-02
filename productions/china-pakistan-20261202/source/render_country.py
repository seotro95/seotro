"""Render the exact requested voice; fixed star tempos are never silently stretched."""
import argparse,concurrent.futures,hashlib,json,os,re,shutil,subprocess,sys,wave
from pathlib import Path
R=Path(__file__).parent;sys.path.insert(0,str(R/'vendor'));os.environ.setdefault('MELO_VIET_ROOT',str(R/'runtime'))
PROFILES=json.loads((R/'VOICE_PROFILES_LOCKED.json').read_text())['profiles'];TIMELINE=json.loads((R/'EN_TIMELINE.json').read_text())['paragraphs'];SR=48000
SLUG={'en':'My_Tieng_Anh','vi':'Viet_Nam_Nam_Minh','es':'Tay_Ban_Nha','fr':'Phap','ja':'Nhat_Ban','ko':'Han_Quoc','de':'Duc','it':'Y','pt':'Bo_Dao_Nha','nl':'Ha_Lan','pl':'Ba_Lan','sv':'Thuy_Dien','da':'Dan_Mach','fi':'Phan_Lan','no':'Na_Uy','cs':'Sec','hi':'An_Do'}
def sha(p):return hashlib.file_digest(Path(p).open('rb'),'sha256').hexdigest()
def secs(p):
 with wave.open(str(p)) as w:return w.getnframes()/w.getframerate()
def ff(args):
 exe=shutil.which('ffmpeg') or __import__('imageio_ffmpeg').get_ffmpeg_exe();subprocess.run([exe,'-v','error','-nostdin','-y',*map(str,args)],check=True)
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
def main(lang):
 profile=next(x for x in PROFILES if x['language']==lang);rows=json.loads((R/'translations'/f'{lang}.json').read_text());assert len(rows)==40
 assert all(r.get('editorial_reviewed') for r in rows),'Translation needs editorial review before voice generation'
 out=R/'audio'/lang;out.mkdir(parents=True,exist_ok=True);D=R/'delivery';D.mkdir(exist_ok=True);raws={};edge=not profile['voice_id'].startswith(('piper:','supertonic:'))
 backend=None
 if profile['voice_id'].startswith('piper:'):import fast_backend as backend
 elif profile['voice_id'].startswith('supertonic:'):import multilingual_backend as backend
 def one(row):
  parts=pieces(row['text'],90) if lang=='fi' else ([row['text']] if edge else pieces(row['text'],110 if lang in ['ja','ko'] else 170))
  files=[];words=[] if edge else None
  for i,text in enumerate(parts):
   path=out/f'raw-{row["id"]:03}-{i+1:02}.wav';meta=path.with_suffix('.json');sig=hashlib.sha256((text+'\0'+profile['voice_id']).encode()).hexdigest()
   if edge:
    from edge_transport import render
    result=render(text,profile['voice_id'],path,{'vi':'vi-VN','es':'es-ES','fr':'fr-FR','pt':'pt-PT','fi':'fi-FI'}[lang],attempts=4)
    chunk_words=json.loads(path.with_suffix('.edge.words.json').read_text());base_offset=round(sum(p['seconds'] for p in files)*1e7)
    words.extend([dict(w,offset=w['offset']+base_offset) for w in chunk_words])
   elif not(path.exists() and meta.exists() and json.loads(meta.read_text()).get('signature')==sig and json.loads(meta.read_text()).get('sha256')==sha(path)):
    result=backend.handle(dict(op='render',language=profile['backend_language'],voice=profile['voice_id'],text=text,output=str(path),threads=int(os.environ.get('VOICE_THREADS','2'))))
    result.update(signature=sig,sha256=sha(path),text_sha256=hashlib.sha256(text.encode()).hexdigest());meta.write_text(json.dumps(result,ensure_ascii=False,indent=2))
   files.append(dict(path=str(path),text=text,seconds=secs(path)))
  print('VOICE_RAW_PARAGRAPH',lang,row['id'],round(sum(p['seconds'] for p in files),3),flush=True)
  return row['id'],files,words
 pending=[]
 # Local model instances are used sequentially; Edge has at most two requests.
 if edge:
  with concurrent.futures.ThreadPoolExecutor(max_workers=1 if lang=='fi' else 2) as ex:
   futures={ex.submit(one,r):r['id'] for r in rows}
   for f in concurrent.futures.as_completed(futures):
    try:k,files,words=f.result();raws[k]=(files,words)
    except Exception as error:pending.append(dict(id=futures[f],error=type(error).__name__));print('VOICE_PENDING',lang,futures[f],type(error).__name__,flush=True)
 else:
  for r in rows:
   k,files,words=one(r);raws[k]=(files,words)
 if pending:
  (out/'PENDING.json').write_text(json.dumps(pending));return 75
 plans=[];overflows=[];prepared=[];cues=[]
 for section in range(1,11):
  group=[r for r in rows if r['section']==section];master=[r for r in TIMELINE if r['section']==section];section_start=master[0]['start'];section_end=master[-1]['end'];section_length=section_end-section_start
  measured=[]
  for row in group:
   files,_=raws[row['id']];lst=out/'join.txt';lst.write_text(''.join("file '"+p['path']+"'\n" for p in files));joined=out/f'joined-{row["id"]:03}.wav'
   ff(['-f','concat','-safe',0,'-i',lst,'-ar',SR,'-ac',1,'-c:a','pcm_s16le',joined]);measured.append((row,files,joined,secs(joined)))
  fixed=profile['fixed_tempo'];cursor=section_start
  if fixed:
   speech=sum(x[3]/fixed for x in measured);gap=section_length-speech
   if gap<0 or gap/4>4:
    overflows.append(dict(section=section,required_seconds=speech,available_seconds=section_length,gap=gap,paragraphs=[dict(id=x[0]['id'],raw_seconds=x[3],text=x[0]['text']) for x in measured]));continue
  for index,(row,files,joined,raw_sec) in enumerate(measured):
   m=next(r for r in master if r['id']==row['id'])
   duration=(raw_sec/fixed+gap/4) if fixed else m['end']-m['start'];tempo=fixed or raw_sec/(duration-.12)
   assert .55<=tempo<=1.65,('Voice pacing needs editorial repair',lang,row['id'],tempo)
   frames=round(duration*SR)
   if index==3:frames=round(section_end*SR)-round(cursor*SR)
   dest=out/f'prepared-{row["id"]:03}.wav';ff(['-i',joined,'-af',f'atempo={tempo:.10f},apad,atrim=end_sample={frames}','-ar',SR,'-ac',1,'-c:a','pcm_s16le',dest]);assert secs(dest)==frames/SR;prepared.append(dest)
   end=cursor+frames/SR
   if edge:
    words=raws[row['id']][1];cues.append(dict(start=cursor,end=end,text=row['text'],word_events=[dict(text=w['text'],start=cursor+w['offset']/1e7/tempo,end=cursor+(w['offset']+w['duration'])/1e7/tempo) for w in words]))
   else:
    pos=cursor
    for part in files:
     length=part['seconds']/tempo;cues.append(dict(start=pos,end=min(end,pos+length),text=part['text']));pos+=length
   plans.append(dict(id=row['id'],section=section,start=cursor,end=end,tempo=tempo,raw_seconds=raw_sec,source_sha256=row['source_sha256'],translated_text_sha256=hashlib.sha256(row['text'].encode()).hexdigest()));cursor=end;joined.unlink()
  assert abs(cursor-section_end)<1/SR
 if overflows:
  (out/'PACING_REVIEW.json').write_text(json.dumps(dict(language=lang,fixed_tempo=fixed,review=overflows),ensure_ascii=False,indent=2));print('FIXED_TEMPO_EDITORIAL_REVIEW_NEEDED',lang,[(x['section'],round(x['gap'],2)) for x in overflows],flush=True);return 76
 assert len(plans)==40
 concat=out/'final.txt';concat.write_text(''.join("file '"+str(p.resolve())+"'\n" for p in prepared));wav=out/'full.wav';mp3=D/f'KARAKORAM_{SLUG[lang]}.mp3'
 ff(['-f','concat','-safe',0,'-i',concat,'-af','loudnorm=I=-19:TP=-2:LRA=8','-ar',SR,'-ac',1,'-c:a','pcm_s16le',wav]);assert secs(wav)==1242
 ff(['-i',wav,'-c:a','libmp3lame','-b:a','128k',mp3]);decoded=out/'decode.wav';ff(['-i',mp3,'-ar',SR,'-ac',1,'-c:a','pcm_s16le',decoded]);assert secs(decoded)==1242;decoded.unlink();wav.unlink()
 (D/'SCRIPTS').mkdir(exist_ok=True);(D/'REPORTS').mkdir(exist_ok=True);(D/'CAPTION_EVENTS').mkdir(exist_ok=True)
 (D/'SCRIPTS'/f'SCRIPT_{lang}.txt').write_text('\n\n'.join(r['text'] for r in rows)+'\n',encoding='utf-8')
 report=dict(status='passed',language=lang,voice_id=profile['voice_id'],backend_language=profile['backend_language'],target_seconds=1242,frames_at_48000=59616000,fixed_tempo=fixed,pitch_shift_applied=False,paragraphs=plans,filename=mp3.name,sha256=sha(mp3),independent_native_listening_review=False,caption_method=('provider sentence metadata' if lang=='fi' else 'provider word metadata') if edge else 'measured separately synthesized phrase audio',source_backend_commit='4f4fa1d72d976d6e2b9c94f906b0e12c6a2cf043')
 (D/'REPORTS'/f'{lang}.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));(D/'CAPTION_EVENTS'/f'{lang}.json').write_text(json.dumps(cues,ensure_ascii=False,indent=2))
 for p in prepared:p.unlink()
 print('COUNTRY_VOICE_COMPLETE',lang,1242,profile['voice_id'],flush=True);return 0
if __name__=='__main__':sys.exit(main(sys.argv[1]))
