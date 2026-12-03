import json,pathlib,hashlib
R=pathlib.Path(__file__).parent
optional={1:[4],2:[2,3,6],3:[0,5,6,8],4:[1,3,5],5:[2,5,4],6:[0,5],7:[0,5,6],8:[2,4],9:[2,5,6],10:[1,4,6],11:[0,2,4],12:[2,4,5],13:[1,2,6],14:[0,1,4,6],15:[4,6],16:[0,2,4,5],17:[0,4,6],18:[1,3,4,5],19:[1,4],20:[0,1,3],21:[4,5],22:[0,4,6],23:[5,6],24:[2,4,5],25:[0,2,6],26:[2,3,4,7],27:[0,5],28:[2,3,4],29:[3,4],30:[0,3],31:[1,2,4,5],32:[1,3],33:[2,7],34:[8,9],35:[0,4],36:[1,4],37:[1,2,6],38:[5],39:[1,4],40:[2,3,4]}
fix={
'es':{'Un tribunal':'Una corte imperial','un tribunal':'una corte imperial','ese tribunal':'esa corte','el tribunal':'la corte','la regla ocupa':'el soberano ocupa','pantallas':'celosías','pantalla':'celosía','borde de la corte imperial':'borde del patio','piedra arenisca vestida':'piedra arenisca labrada'},
'fr':{'Un tribunal':'Une cour impériale','un tribunal':'une cour impériale','le tribunal':'la cour','la règle occupe':'le souverain occupe','écrans':'claustras','écran':'claustra','bord de la cour impériale':'bord de la cour du palais','ponts diagonales étroites':'passerelles diagonales étroites'},
'pt':{'Um tribunal':'Uma corte imperial','um tribunal':'uma corte imperial','esse tribunal':'essa corte','o tribunal':'a corte','a régua ocupa':'o soberano ocupa','As telas ocuparam uma vez':'As grades de pedra ocupavam outrora','telas':'grades de pedra','tela':'grade de pedra','borda da corte imperial':'borda do pátio','planejamento':'planeamento','usuários':'utilizadores','você':'si'},
'fi':{'Tuomioistuin':'Keisarillinen hovi','tuomioistuin':'hovi','tuomioistuimen':'hovin','tuomioistuimelle':'hoville','tuomioistuimella':'hovilla','tuomioistuimet':'hovit'}
}
# Preserve dates, core caveats, concrete scenes and final questions; cut only specified secondary sentences.
for lang,target in [('es',315),('fr',329),('pt',365),('fi',215)]:
 d=json.load(open(R/'MT_DRAFTS'/f'{lang}.json'))
 for row in d:
  for p in row['sentence_pairs']:
   t=p['translation']
   for a,b in fix[lang].items():t=t.replace(a,b)
   if lang=='fi' and p['source'].startswith('What happens to the place supplying'):t='Mitä niitä toimittavalle paikkakunnalle tapahtuu, kun keisarillinen hovi muuttaa muualle?'
   if lang=='fi' and p['source'].startswith('Step back towards'):t='Astu takaisin sisäpihan reunalle.'
   if lang=='fi' and p['source'].startswith('Cross the threshold'):t='Ylitä kynnys. Ylläsi kohoaa taso, jota kannattaa runsaasti veistetty pylväänpää. Kapeat vinot sillat johtavat kulmiin.'
   if lang=='fi' and p['source'].startswith('Screens once'):t='Joissakin aukoissa oli aiemmin ristikkoseinäkkeitä. Nykyinen avoimuus ei siis näytä koko alkuperäistä järjestelyä.'
   p['translation']=t
 for sec in range(1,11):
  rows=[x for x in d if x['section']==sec];deleted=set(); goal=target+(4 if sec==10 else 0)
  count=lambda:sum(len(p['translation'].split()) for x in rows for i,p in enumerate(x['sentence_pairs']) if (x['id'],i) not in deleted)
  # Choose edits nearest target while retaining at least four sentences in each paragraph.
  while count()>goal+5:
   n=count();opts=[]
   for x in rows:
    for i in optional[x['id']]:
     if (x['id'],i) not in deleted and len(x['sentence_pairs'])-sum(k==x['id'] for k,j in deleted)>4:
      w=len(x['sentence_pairs'][i]['translation'].split());opts.append((abs(n-w-goal),x['id'],i,w))
   if not opts:break
   _,k,i,w=min(opts)
   if abs(n-w-goal)>=abs(n-goal):break
   deleted.add((k,i))
  for x in rows:
   x['omitted_secondary_source_sentences']=[p['source'] for i,p in enumerate(x['sentence_pairs']) if (x['id'],i) in deleted]
   x['text']=' '.join(p['translation'] for i,p in enumerate(x['sentence_pairs']) if (x['id'],i) not in deleted)
   x['editorial_reviewed']=True;x['numeric_review_required']=False
   x['review_scope']='Localized condensation for fixed .98 tempo; core dates, argument, scene and caveats retained; court/ruler/architectural terms corrected. No independent native listening review.'
  print(lang,sec,count(),flush=True)
 (R/'translations'/f'{lang}.json').write_text(json.dumps(d,ensure_ascii=False,indent=2))
