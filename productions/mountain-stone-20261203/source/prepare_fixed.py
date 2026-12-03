import pathlib,json
R=pathlib.Path('.')
starts={
1:['The real question is sharper'],2:['The missing link matters'],3:['Those are separate events.','Then remove the people'],4:['We can keep the view','The next place turns'],
5:["The city's main medieval history"],6:['Its arrangement depends','Look at one contact','The achievement grows'],7:['Here a more precise','Architecture can make power','A tower can announce'],8:['Separate the known builders'],
9:['Its scale is almost intimate'],10:['From the forest','Move closer and they separate'],11:['A modest room above','Solitude at the top'],12:['Keep that distinction','The broad setting'],
13:['The human and historical','The astonishing feature'],14:['That makes planning','The negative space'],15:['Picture a worker examining','Material knowledge'],16:['That is different','The temple remains remarkable','Now follow the idea'],
17:['This is a living religious','Its story includes'],18:['Calling every example','Let the camera','A descending path turns'],19:['Water introduces','The question is not only','A visitor sees'],20:['Our next destination'],
21:['A distant view','Move the viewpoint a little'],22:['No mason has entered','It tells us what'],23:['Look beyond the neatest','An extraordinary photograph'],24:['It is a limit','In Sardinia'],
26:['The ruins are not evidence','A tower alone'],27:['That variety matters','The stone doorway has not','One surviving view'],28:['In New Hampshire'],29:['The task is to examine'],
30:['The questions connect','This is the same problem'],31:['Testing the proposal means'],32:['We should not replace'],33:['Nearby quarry blocks','Notice the distinction.','The quarry giant'],
34:[],35:['A line on a diagram'],36:['It removes a misleading','Now return to our opening seam.'],37:['These are not interchangeable','Each asks for a different'],38:['The closer view','It restores the decisions','Skill becomes visible'],39:['Put those lessons together'],40:['That is the boundary','Our opening seam finally','The stones can tell']}
for lang,goal in [('es',300),('fr',317),('pt',348),('fi',216)]:
 d=json.load(open(R/f'FIXED_REVIEWED_FULL_{lang}.json'))
 for sec in range(1,11):
  rows=[x for x in d if x['section']==sec];drop=set();target=goal+(4 if sec==10 else 0)
  def count():
   return sum(len(x['text'].split()) if x.get('manual_override') else sum(len(p['translation'].split()) for i,p in enumerate(x['sentence_pairs']) if (x['id'],i) not in drop) for x in rows)
  while count()>target+4:
   n=count();options=[]
   for x in rows:
    if x.get('manual_override'):continue
    if len(x['sentence_pairs'])-sum(k==x['id'] for k,i in drop)<=3:continue
    for i,p in enumerate(x['sentence_pairs']):
     if (x['id'],i) in drop:continue
     if any(p['source'].startswith(s) for s in starts.get(x['id'],[])):
      w=len(p['translation'].split());options.append((abs(n-w-target),x['id'],i))
   if not options:break
   delta,k,i=min(options)
   if delta>=abs(n-target):break
   drop.add((k,i))
  for x in rows:
   if not x.get('manual_override'):x['text']=' '.join(p['translation'] for i,p in enumerate(x['sentence_pairs']) if (x['id'],i) not in drop)
   x['omitted_secondary_source_sentences']=[p['source'] for i,p in enumerate(x['sentence_pairs']) if (x['id'],i) in drop]
   x['pacing_edit']='Secondary source sentences condensed for fixed .98 tempo. All40paragraphs retained, core dates, mechanisms and chapter transitions retained. Native timing to be verified.'
  print(lang,sec,count())
 (R/'translations'/f'{lang}.json').write_text(json.dumps(d,ensure_ascii=False,indent=2))
