import json,pathlib
R=pathlib.Path('.')
dry={
'nl':'Een drooggestapelde stenen muur is geen stapel die de zwaartekracht zomaar negeert.',
'pl':'Mur z kamienia bez zaprawy nie jest stosem, który ignoruje grawitację.',
'sv':'En kallmur är ingen stenhög som kan strunta i tyngdkraften.',
'da':'En tørmur er ikke en stenbunke, der kan ignorere tyngdekraften.',
'no':'En tørrmur er ikke en steinhaug som kan ignorere tyngdekraften.',
'cs':'Zeď z kamenů bez malty není hromada, která by mohla ignorovat gravitaci.',
'es':'Un muro de piedra seca no es una pila que ignore la gravedad.',
'fr':'Un mur de pierres sèches ne peut pas ignorer les lois de la gravité.',
'pt':'Um muro de pedra seca não é uma pilha que ignora as forças da gravidade.'}
weather={'pl':'Wietrzenie i erozja mogą poszerzać spękania i odsłaniać pozostałe bloki.','sv':'Vittring och erosion kan vidga sprickorna och blottlägga de kvarvarande blocken.','pt':'A meteorização e a erosão podem alargar essas fraturas e expor os blocos restantes.'}
for l,t in dry.items():
 p=R/'translations'/f'{l}.json';d=json.load(open(p));x=d[5];found=False
 for pair in x['sentence_pairs']:
  if pair['source'].startswith('A dry wall'):
   old=pair['translation'];assert old in x['text'];x['text']=x['text'].replace(old,t);pair['translation']=t;found=True
 assert found
 if l in weather:
  x=d[21]
  for pair in x['sentence_pairs']:
   if pair['source'].startswith('Weathering'):
    old=pair['translation'];assert old in x['text'];x['text']=x['text'].replace(old,weather[l]);pair['translation']=weather[l]
 p.write_text(json.dumps(d,ensure_ascii=False,indent=2));print('TECHNICAL_TERM_CORRECTION',l)
