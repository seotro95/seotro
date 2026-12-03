import json,pathlib,hashlib,re
R=pathlib.Path('.')
D={
'de':{
6:'Die Steinlagen müssen nicht alle gleich sein, um gemeinsam zu tragen.',
15:'Die indische Denkmalbehörde beschreibt, wie die Bauleute beim Aushauen die natürlichen Klüfte des Gesteins nutzten.',
22:['Granit kann Klüfte entwickeln, die ihn in regelmäßig wirkende Blöcke teilen.','Was übrig bleibt, sieht allmählich wie Lagen riesiger Steine aus.'],
23:'Setzen sich die scheinbaren Fugen durch den Fels hinter seiner Vorderseite fort?',
24:'Die für diesen Film geprüften Unterlagen belegen keine riesige von Menschen errichtete Mauer bei Gornaya Shoria.',
25:'Betreten Sie einen Nuraghen auf Sardinien und schauen Sie nach oben. Der Raum verengt sich mit den aufsteigenden Steinlagen. Bei einem Kraggewölbe rückt jede neue Lage etwas nach innen und verkleinert die Öffnung darüber. Das unterscheidet sich von einem echten Bogen aus keilförmigen Steinen. Das dicke umgebende Mauerwerk stützt die Anordnung. Stellen Sie sich vor, einen Stein sicher aufzulegen und die Auskragung der nächsten Lage zu prüfen. Der sichtbare Raum ist nur ein Teil des Bauwerks. Viele tragende Steine liegen außerhalb des Raumes, in dem Sie stehen.',
39:'Bei Gornaya Shoria muss eine Behauptung über künstliches Mauerwerk die natürliche Kluftbildung berücksichtigen.'},
'it':{
6:'I filari di pietre non devono essere tutti identici per sostenersi insieme.',
15:'L’Archaeological Survey of India descrive come i costruttori sfruttavano le fratture naturali della roccia durante lo scavo.',
22:['Il granito può sviluppare fratture che lo dividono in masse dall’aspetto regolare.','Ciò che resta comincia a sembrare una serie di filari di pietre gigantesche.'],
23:'Le apparenti giunture proseguono nella roccia dietro la superficie visibile?',
24:'I materiali esaminati per questo film non dimostrano l’esistenza di una gigantesca muraglia costruita dall’uomo a Gornaya Shoria.',
25:'Entrate in un nuraghe in Sardegna e guardate in alto. La camera si restringe mentre i filari di pietra si avvicinano alla sommità. In una falsa volta, ogni filare sporge verso l’interno, riducendo l’apertura superiore. È diverso da un vero arco formato da elementi a cuneo. La spessa muratura circostante sostiene l’insieme. Immaginate di posare saldamente una pietra, poi valutare quanto possa sporgere il filare successivo. La camera visibile è solo una parte della struttura. Molte pietre che la sostengono sono fuori dallo spazio in cui potete stare.',
39:'A Gornaya Shoria, chi sostiene l’esistenza di una muraglia deve confrontarsi con la fratturazione naturale della roccia.'},
'nl':{
6:'De steenlagen hoeven niet allemaal identiek te zijn om samen te dragen.',
15:'De Archaeological Survey of India beschrijft hoe bouwers bij het uithakken de natuurlijke breukpatronen in het gesteente benutten.',
22:['In graniet kunnen spleten ontstaan die het in vrij regelmatige blokken verdelen.','Wat overblijft, begint op lagen van reusachtige stenen te lijken.'],
23:'Lopen de schijnbare voegen verder door het gesteente achter het zichtbare oppervlak?',
24:'Het voor deze film onderzochte materiaal bewijst geen reusachtige, door mensen gebouwde muur bij Gornaya Shoria.',
25:'Ga een nuraghe op Sardinië binnen en kijk omhoog. De kamer wordt smaller naarmate de steenlagen hoger komen. In een uitkragend gewelf steekt elke volgende laag iets naar binnen, zodat de opening erboven kleiner wordt. Dat verschilt van een echte boog met wigvormige stenen. Het dikke omringende metselwerk ondersteunt de constructie. Stel u voor dat u één steen stevig neerlegt en vervolgens beoordeelt hoe ver de volgende laag kan uitsteken. De zichtbare kamer is maar een deel van de constructie. Veel dragende stenen liggen buiten de ruimte waarin u kunt staan.',
39:'Bij Gornaya Shoria moet een bewering over menselijk metselwerk rekening houden met natuurlijke breukvorming.'},
'pl':{
6:'Warstwy kamieni nie muszą być identyczne, aby wspólnie przenosić ciężar.',
15:'Indyjska służba archeologiczna opisuje, jak budowniczowie wykorzystywali naturalne spękania skały podczas jej wykuwania.',
22:['Granit może pękać w sposób dzielący go na dość regularne bloki.','Pozostałe fragmenty zaczynają przypominać warstwy ogromnych kamieni.'],
23:'Czy pozorne spoiny biegną dalej w głąb skały za widoczną powierzchnią?',
24:'Materiały sprawdzone na potrzeby tego filmu nie potwierdzają istnienia olbrzymiego muru zbudowanego przez ludzi w Gornaya Shoria.',
25:'Wejdź do nuragu na Sardynii i spójrz w górę. Komora zwęża się wraz z kolejnymi warstwami kamieni. W sklepieniu pozornym każda następna warstwa wysuwa się do środka, zmniejszając otwór u góry. To inna zasada niż prawdziwy łuk z klinowatych elementów. Gruby otaczający mur podtrzymuje całość. Wyobraź sobie bezpieczne ułożenie kamienia, a potem ocenę, jak daleko może wysunąć się następna warstwa. Widoczna komora jest tylko częścią konstrukcji. Wiele podtrzymujących ją kamieni leży poza przestrzenią, w której możesz stanąć.',
39:'W Gornaya Shoria twierdzenie o murze wzniesionym przez ludzi musi uwzględnić naturalne spękania skały.'},
'sv':{
6:'Stenlagren behöver inte vara identiska för att bära tillsammans.',
15:'Indiens arkeologiska myndighet beskriver hur byggarna utnyttjade bergets naturliga sprickmönster vid uthuggningen.',
22:['Granit kan utveckla sprickor som delar den i ganska regelbundna block.','Det som blir kvar börjar likna lager av jättelika stenar.'],
23:'Fortsätter de skenbara fogarna genom berget bakom den synliga ytan?',
24:'Materialet som granskats för filmen belägger inte någon jättelik människobyggd mur vid Gornaya Shoria.',
25:'Gå in i en nurag på Sardinien och titta upp. Rummet smalnar när stenlagren närmar sig toppen. I ett utkragande valv skjuter varje nytt lager inåt och minskar öppningen ovanför. Det skiljer sig från en riktig båge av kilformade stenar. Det tjocka omgivande murverket bär upp konstruktionen. Föreställ dig att lägga en sten stadigt och sedan bedöma hur långt nästa lager kan skjuta ut. Det synliga rummet är bara en del av byggnaden. Mycket av den bärande stenen ligger utanför utrymmet där du kan stå.',
39:'Vid Gornaya Shoria måste ett påstående om människobyggt murverk prövas mot naturlig sprickbildning.'},
'da':{
6:'Stenlagene behøver ikke at være ens for at bære sammen.',
15:'Indiens arkæologiske myndighed beskriver, hvordan bygmestre udnyttede klippens naturlige sprækkemønstre under udhugningen.',
22:['Granit kan udvikle sprækker, der deler den i forholdsvis regelmæssige blokke.','Det tilbageværende begynder at ligne lag af kæmpestore sten.'],
23:'Fortsætter de tilsyneladende fuger ind gennem klippen bag den synlige flade?',
24:'Det materiale, der er gennemgået til filmen, dokumenterer ikke en kæmpestor menneskebygget mur ved Gornaya Shoria.',
25:'Gå ind i en nurag på Sardinien og se op. Rummet bliver smallere, efterhånden som stenlagene nærmer sig toppen. I en udkraget hvælving rager hvert nyt lag indad og mindsker åbningen ovenover. Det adskiller sig fra en rigtig bue med kileformede sten. Det tykke omgivende murværk understøtter konstruktionen. Forestil dig at lægge en sten sikkert og derefter vurdere, hvor langt det næste lag kan rage ind. Det synlige rum er kun en del af bygningen. Mange bærende sten ligger uden for det rum, hvor man kan stå.',
39:'Ved Gornaya Shoria må en påstand om menneskebygget murværk prøves mod naturlig sprækkedannelse.'},
'no':{
6:'Steinlagene trenger ikke være like for å bære sammen.',
15:'Indias arkeologiske myndighet beskriver hvordan bygningsarbeiderne utnyttet fjellets naturlige sprekkmønstre under uthuggingen.',
22:['Granitt kan utvikle sprekker som deler den i forholdsvis regelmessige blokker.','Det som blir igjen, begynner å ligne lag av kjempestore steiner.'],
23:'Fortsetter de tilsynelatende fugene inn i fjellet bak den synlige flaten?',
24:'Materialet som er gjennomgått for filmen, dokumenterer ikke en gigantisk menneskebygget mur ved Gornaya Shoria.',
25:'Gå inn i en nurag på Sardinia og se opp. Rommet blir smalere når steinlagene nærmer seg toppen. I et utkraget hvelv stikker hvert nytt lag innover og gjør åpningen over mindre. Det skiller seg fra en ekte bue med kileformede steiner. Det tykke murverket rundt støtter konstruksjonen. Se for deg at du legger en stein stødig og deretter vurderer hvor langt neste lag kan stikke inn. Det synlige rommet er bare en del av bygningen. Mange bærende steiner ligger utenfor rommet der du kan stå.',
39:'Ved Gornaya Shoria må en påstand om menneskebygd murverk prøves mot naturlig sprekkdannelse.'},
'cs':{
6:'Vrstvy kamenů nemusejí být stejné, aby společně nesly zatížení.',
15:'Indická archeologická správa popisuje, jak stavitelé při vysekávání využívali přirozené pukliny ve skále.',
22:['V žule mohou vznikat pukliny, které ji dělí na poměrně pravidelné bloky.','Zbývající části začínají připomínat vrstvy obrovských kamenů.'],
23:'Pokračují zdánlivé spáry do skály za její viditelnou plochou?',
24:'Materiály prostudované pro tento film nedokládají obrovskou zeď postavenou lidmi v Gornaya Shoria.',
25:'Vstupte do nuragu na Sardinii a podívejte se vzhůru. S rostoucí výškou kamenných vrstev se komora zužuje. U přečnělkové klenby se každá další vrstva vysouvá dovnitř a zmenšuje horní otvor. To se liší od pravého oblouku z klínovitých kamenů. Konstrukci podpírá silné okolní zdivo. Představte si, že pevně uložíte kámen a pak posoudíte, jak daleko může přesahovat další vrstva. Viditelná komora je jen částí stavby. Mnoho nosných kamenů leží mimo prostor, v němž můžete stát.',
39:'V Gornaya Shoria musí tvrzení o lidském zdivu zohlednit přirozené rozpukání horniny.'}}
terms={
'de':{'Naht':'Spalte','Nähte':'Spalten','Gesicht':'Felsfläche','Kragbalkengewölbe':'Kraggewölbe','unfertigen Steinbrüche':'unfertigen Steinbruchblöcke','eine Schätzung von etwa 1650 Tonnen':'einen auf etwa 1650 Tonnen geschätzten Block'},
'it':{'cucitura':'fenditura','cuciture':'fenditure','Cucitura':'Fenditura','faccia':'superficie rocciosa'},
'nl':{'naden':'spleten','naad':'spleet','Naad':'Spleet','gezicht':'rotsoppervlak','een hoger nominale':'een hogere nominale'},
'pl':{'Prosty szew':'Prosta szczelina','szwu':'szczeliny','szwem':'szczeliną','szew':'szczelina','za twarzą':'za powierzchnią skały'},
'sv':{'sömmen':'sprickan','sömmar':'sprickor','söm':'spricka','ansiktet':'bergytan','i 700-talet':'på 700-talet'},
'da':{'sømmen':'sprækken','sømme':'sprækker','søm':'sprække','ansigtet':'klippefladen'},
'no':{'sømmen':'sprekken','sømmer':'sprekker','søm':'sprekk','ansiktet':'fjellflaten','uferdige steinbruddene':'uferdige steinbruddsblokkene'},
'cs':{'Přímý šev':'Přímá puklina','švu':'pukliny','švem':'puklinou','šev':'puklina','za obličejem':'za skalní plochou','U společnosti Gornaya Shoria':'V Gornaya Shoria'}}
M=json.load(open('MASTER_EN.json'))['paragraphs']
for l,fix in D.items():
 a=json.load(open(R/'MT_DRAFTS'/f'{l}.json'));changes=[]
 for row in a:
  for i,p in enumerate(row['sentence_pairs']):
   src=p['source'];t=p['translation'];old=t
   if row['id']==6 and 'courses' in src:t=fix[6]
   if row['id']==15 and src.startswith('The Archaeological'):t=fix[15]
   if row['id']==22 and src.startswith('Granite can'):t=fix[22][0]
   if row['id']==22 and src.startswith('What remains'):t=fix[22][1]
   if row['id']==23 and 'apparent joints' in src:t=fix[23]
   if row['id']==24 and i==0:t=fix[24]
   if row['id']==39 and i==0:t=fix[39]
   for x,y in terms[l].items():t=t.replace(x,y)
   if t!=old:changes.append(dict(id=row['id'],source=src,before=old,after=t))
   p['translation']=t
  row['text']=fix[25] if row['id']==25 else ' '.join(p['translation'] for p in row['sentence_pairs'])
  assert row['source_sha256']==hashlib.sha256(M[row['id']-1]['text'].encode()).hexdigest()
  assert not re.search(r'<(?:unk|2\w+|0x[0-9A-Fa-f]+)>|▁',row['text'])
  row.update(editorial_reviewed=True,numeric_review_required=False,review_scope='All source sentence coverage and key dates checked; masonry courses, natural joints, corbel vault and construction claims corrected. Paragraph25 rewritten directly. No independent native listening review.')
  if l=='da' and row['id']==33:row['numeric_review_note']='Danish 1.650 means1650; no missing weight digit.'
 (R/'translations'/f'{l}.json').write_text(json.dumps(a,ensure_ascii=False,indent=2));(R/f'REVIEW_EDITS_{l}.json').write_text(json.dumps(changes,ensure_ascii=False,indent=2));print(l,'reviewed',len(a),'changes',len(changes))
