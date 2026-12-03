import json,pathlib,hashlib
R=pathlib.Path('.')
D={
'es':{
6:'Las hiladas de piedra no necesitan ser idénticas para trabajar juntas.',
15:'El Archaeological Survey of India describe cómo los constructores aprovechaban las fracturas naturales de la roca durante la excavación.',
22:['El granito puede desarrollar fracturas que lo dividen en masas de aspecto regular.','Lo que queda empieza a parecer hiladas de piedras gigantes.'],
23:'¿Las aparentes juntas continúan por la roca detrás de la superficie visible?',
24:'El material revisado para esta película no demuestra la existencia de una enorme muralla construida por humanos en Gornaya Shoria.',
25:'Entra en un nuraghe de Cerdeña y mira hacia arriba. La cámara se estrecha al subir las hiladas de piedra. En una falsa bóveda, cada hilada sobresale hacia dentro y reduce la abertura superior. Es distinto de un arco verdadero formado con piedras en cuña. La gruesa mampostería que rodea la cámara sostiene el conjunto. Imagina colocar una piedra firme y decidir cuánto puede sobresalir la siguiente hilada. La cámara visible es solo parte de la estructura. Muchas piedras que la sostienen están fuera del espacio donde puedes situarte.',
39:'En Gornaya Shoria, cualquier afirmación sobre mampostería humana debe contrastarse con las fracturas naturales de la roca.'},
'fr':{
6:'Les assises de pierre ne doivent pas être identiques pour porter ensemble.',
15:'L’Archaeological Survey of India décrit comment les bâtisseurs utilisaient les fractures naturelles de la roche pendant l’excavation.',
22:['Le granite peut développer des fractures qui le divisent en masses assez régulières.','Ce qui reste commence à ressembler à des assises de pierres géantes.'],
23:'Les joints apparents se prolongent-ils dans la roche derrière la face visible ?',
24:'Les documents examinés pour ce film ne démontrent pas l’existence d’une immense muraille bâtie par des humains à Gornaya Shoria.',
25:'Entrez dans un nuraghe de Sardaigne et levez les yeux. La chambre se rétrécit à mesure que montent les assises de pierre. Dans une voûte en encorbellement, chaque assise avance vers l’intérieur et réduit l’ouverture supérieure. Cela diffère d’un véritable arc composé de pierres en coin. L’épaisse maçonnerie autour soutient l’ensemble. Imaginez poser une pierre fermement, puis évaluer le débord de l’assise suivante. La chambre visible n’est qu’une partie de la structure. Beaucoup de pierres porteuses sont hors de l’espace où vous pouvez vous tenir.',
39:'À Gornaya Shoria, toute affirmation de maçonnerie humaine doit être confrontée à la fracturation naturelle de la roche.'},
'pt':{
6:'As fiadas de pedra não têm de ser idênticas para trabalharem em conjunto.',
15:'O Archaeological Survey of India descreve como os construtores aproveitavam as fraturas naturais da rocha durante a escavação.',
22:['O granito pode desenvolver fraturas que o dividem em massas de aspeto regular.','O que resta começa a parecer fiadas de pedras gigantes.'],
23:'As aparentes juntas continuam na rocha por trás da face visível?',
24:'O material analisado para este filme não demonstra a existência de uma enorme muralha construída por pessoas em Gornaya Shoria.',
25:'Entre num nuraghe na Sardenha e olhe para cima. A câmara estreita-se com a subida das fiadas de pedra. Numa falsa abóbada, cada fiada avança para dentro, reduzindo a abertura superior. É diferente de um arco verdadeiro com pedras em cunha. A espessa alvenaria em redor sustenta o conjunto. Imagine assentar uma pedra com firmeza e avaliar quanto pode avançar a fiada seguinte. A câmara visível é apenas parte da estrutura. Muitas pedras de suporte ficam fora do espaço onde se pode estar de pé.',
39:'Em Gornaya Shoria, uma alegação de alvenaria humana tem de ser confrontada com a fraturação natural da rocha.'},
'fi':{
6:'Kivikerrosten ei tarvitse olla samanlaisia kantaakseen yhdessä.',
15:'Intian arkeologinen virasto kuvaa, miten rakentajat hyödynsivät kallion luonnollisia halkeamia louhinnassa.',
22:['Graniittiin voi syntyä halkeamia, jotka jakavat sen säännöllisen näköisiin lohkoihin.','Jäljelle jäävä alkaa muistuttaa valtavien kivien kerroksia.'],
23:'Jatkuvatko näennäiset saumat kallioon näkyvän pinnan taakse?',
24:'Tätä elokuvaa varten tutkittu aineisto ei osoita Gornaya Shoriassa olevan ihmisten rakentamaa jättimuuria.',
25:'Astu nuragheen Sardiniassa ja katso ylös. Kammio kapenee kivikerrosten noustessa. Tässä valeholvissa jokainen uusi kerros työntyy sisäänpäin ja pienentää yläpuolista aukkoa. Se eroaa oikeasta kaaresta, joka kootaan kiilamaisista kivistä. Paksu ympäröivä muuraus tukee rakennetta. Kuvittele asettavasi kiven tukevasti ja arvioivasi, kuinka pitkälle seuraava kerros voi ulottua. Näkyvä kammio on vain osa rakennetta. Suuri osa kantavista kivistä on sen tilan ulkopuolella, jossa voit seistä.',
39:'Gornaya Shoriassa väitettä ihmisten rakentamasta muurista on verrattava kallion luonnolliseen halkeiluun.'}}
terms={
'es':{'Una costura recta':'Una grieta recta','costuras':'grietas','costura':'grieta','cursos de piedra':'hiladas de piedra','cursos sucesivos':'hiladas sucesivas','cara de montaña':'pared de roca','detrás de la cara':'detrás de la superficie rocosa'},
'fr':{'Une couture droite':'Une fissure droite','coutures':'fissures','couture':'fissure','parcours de pierres':'assises de pierre','cours successifs':'assises successives','derrière le visage':'derrière la face rocheuse'},
'pt':{'Uma costura reta':'Uma fenda reta','costuras':'fendas','costura':'fenda','cursos de pedra':'fiadas de pedra','cursos sucessivos':'fiadas sucessivas','atrás do rosto':'por trás da face rochosa','arquitetônica':'arquitetónica','guindastes':'gruas','planejamento':'planeamento','Nossa':'A nossa','nosso':'nosso'},
'fi':{'Suora sauma':'Suora halkeama','saumasta':'halkeamasta','saumaan':'halkeamaan','sauma on':'halkeama on','seuraava kurssi':'seuraava kivikerros','kivien kursseja':'kivikerroksia'}}
for l,fix in D.items():
 a=json.load(open(R/'MT_DRAFTS'/f'{l}.json'))
 for row in a:
  for i,p in enumerate(row['sentence_pairs']):
   src=p['source'];t=p['translation']
   if row['id']==6 and 'courses' in src:t=fix[6]
   if row['id']==15 and src.startswith('The Archaeological'):t=fix[15]
   if row['id']==22 and src.startswith('Granite can'):t=fix[22][0]
   if row['id']==22 and src.startswith('What remains'):t=fix[22][1]
   if row['id']==23 and 'apparent joints' in src:t=fix[23]
   if row['id']==24 and i==0:t=fix[24]
   if row['id']==39 and i==0:t=fix[39]
   for x,y in terms[l].items():t=t.replace(x,y)
   p['translation']=t
  row['text']=fix[25] if row['id']==25 else ' '.join(p['translation'] for p in row['sentence_pairs'])
  if row['id']==25:row['manual_override']=True
  row.update(editorial_reviewed=True,review_scope='Source facts, dates and sentence coverage checked; masonry courses, natural fractures and corbel vault corrected. Paragraph25 rewritten directly. Fixed-tempo condensation follows. No independent native listening review.')
 (R/'translations'/f'{l}.json').write_text(json.dumps(a,ensure_ascii=False,indent=2));(R/f'FIXED_REVIEWED_FULL_{l}.json').write_text(json.dumps(a,ensure_ascii=False,indent=2));print(l,sum(len(x['text'].split()) for x in a))
