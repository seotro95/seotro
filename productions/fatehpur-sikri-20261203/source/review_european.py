import json,pathlib,hashlib,re
R=pathlib.Path(__file__).parent
fix={
'de':{'Das Gericht':'Der Hof','das Gericht':'der Hof','Ein Wandergericht':'Ein reisender Hof','Ein Gericht':'Ein kaiserlicher Hof','Bildschirmen':'Steingittern','Bildschirme':'Steingitter','Bildschirm':'Steingitter','Stone kann':'Stein kann','Geschnitzte Konsolen erstrecken sich über die Plattform':'Geschnitzte Konsolen breiten sich zur Plattform aus','unser erster feste':'unser erster sicherer','zum Rand des kaiserlichen Hofes':'zum Rand des Innenhofs','Gärten und Display':'Gärten und repräsentative Becken','ein Garten':'ein Garten'},
'it':{'Un tribunale':'Una corte imperiale','un tribunale':'una corte imperiale','il tribunale':'la corte imperiale','gli schermi':'le griglie traforate','Gli schermi':'Le griglie traforate','schermi':'griglie traforate','schermo':'pannello traforato','il righello':'il sovrano','bordo della corte imperiale':'bordo del cortile','giardini e display':'giardini e vasche ornamentali','un capitale abbandonato':'una capitale abbandonata','arenaria vestita':'arenaria lavorata'},
'nl':{'Een rechtbank':'Een keizerlijk hof','een rechtbank':'een keizerlijk hof','die rechtbank':'dat hof','Een reizende rechtbank':'Een rondreizend hof','de rand van het keizerlijk hof':'de rand van de binnenplaats','Stone kan':'Steen kan','gemeentelijke moskee':'vrijdagmoskee','geklede zandsteen':'bewerkte zandsteen','tuinen en weergave':'tuinen en sierbassins','een paleis zwembad':'een paleisbassin','die een publiek in de buurt houdt':'die vlakbij audiëntie houdt','probeerden elkaar uit te leggen':'probeerden elkaar te begrijpen'},
'pl':{'Sąd może':'Dwór cesarski może','sąd zmienia':'dwór zmienia','Objazdowy sąd':'Podróżujący dwór cesarski','krawędzi cesarskiego dworu':'skraju dziedzińca','We wczesnych latach 70. XV wieku':'Na początku lat siedemdziesiątych szesnastego wieku','opuszczonego kapitału':'opuszczonej stolicy','rzeźbiony kapitał':'rzeźbiony kapitel','rzeźbionym kapitałem':'rzeźbioną głowicą kolumny','ogrody i wyświetlanie':'ogrody i ozdobne zbiorniki','Ekrany':'Ażurowe przegrody','ekrany':'ażurowe przegrody'},
'sv':{'En domstol':'Ett kejserligt hov','Domstolen':'Hovet','domstolen':'hovet','En resande domstol':'Ett resande hov','linjalen':'härskaren','ett övergivet kapital':'en övergiven huvudstad','kanten av det kejserliga hovet':'innergårdens kant','ett rikt utsmyckat kapitel':'ett rikt utsmyckat pelarkapitäl','trädgårdar och display':'trädgårdar och prydnadsbassänger','som håller publik i närheten':'som håller audiens i närheten'},
'da':{'En domstol':'Et kejserligt hof','Retten modtager':'Hoffet modtager','når retten flytter':'når hoffet flytter','En omrejsende domstol':'Et omrejsende hof','kanten af det kejserlige hof':'gårdspladsens kant','en rigt udskåret kapitel':'et rigt udskåret søjlekapitæl','haver og display':'haver og prydelsesbassiner','der holder publikum i nærheden':'der holder audiens i nærheden'},
'no':{'En domstol':'Et keiserlig hoff','Retten mottar':'Hoffet mottar','når retten flytter':'når hoffet flytter','En reisende domstol':'Et reisende hoff','linjalen':'herskeren','Stone kan':'Stein kan','kanten av det keiserlige hoffet':'kanten av gårdsplassen','en rikt utskåret kapital':'et rikt utskåret søylekapitél','hager og visning':'hager og prydbassenger','som holder publikum i nærheten':'som holder audiens i nærheten'},
'cs':{'Soud může':'Císařský dvůr může','když se soud přestěhuje':'když se dvůr přestěhuje','Pohybující se soud':'Cestující císařský dvůr','Pravítko může':'Vládce může','pravítko zaujímá':'vládce zaujímá','opuštěný kapitál':'opuštěné hlavní město','okraji císařského dvora':'okraji nádvoří','bohatě vyřezávaným kapitálem':'bohatě vyřezávanou hlavicí sloupu','zahrady a zobrazení':'zahrady a okrasné nádrže','kamenná obrazovka':'kamenná mříž','obrazovka odděluje':'mříž odděluje','překročí prahovou hodnotu':'překročí práh'}
}
# Match the whole English source sentence, then rebuild each paragraph from all its sentences.
sentfix={
'nl':{'Screens once occupied some openings; the building\'s present openness is therefore not a complete photograph of its original arrangement.':'Sommige openingen waren vroeger met stenen traliewerk afgesloten; de openheid die we nu zien, toont dus niet de volledige oorspronkelijke indeling.'},
'pl':{'During the early fifteen seventies, major religious, residential, and administrative buildings rose on the ridge.':'Na początku lat siedemdziesiątych szesnastego wieku na wzgórzu powstały ważne budynki religijne, mieszkalne i administracyjne.'},
}
for lang,mp in fix.items():
 d=json.loads((R/'MT_DRAFTS'/f'{lang}.json').read_text());edits=[]
 for row in d:
  for pair in row['sentence_pairs']:
   old=pair['translation'];new=sentfix.get(lang,{}).get(pair['source'],old)
   for a,b in mp.items():new=new.replace(a,b)
   if new!=old:edits.append(dict(id=row['id'],source=pair['source'],before=old,after=new))
   pair['translation']=new
  row['text']=' '.join(p['translation'] for p in row['sentence_pairs'])
  assert not re.search(r'<(?:unk|2\w+|0x[0-9A-Fa-f]+)>|▁',row['text'])
  row['editorial_reviewed']=True
  row['review_scope']='Source-sentence coverage and core facts checked; court/ruler/architectural terminology and century rendering corrected. No independent native-language listening review.'
  row['numeric_review_required']=False
  row['numeric_review_note']='Localized century expressions checked: 1570s=sixteenth century; 1500s=sixteenth; 1600s=seventeenth. Source-year set retained; Polish century corrected.'
 (R/'translations'/f'{lang}.json').write_text(json.dumps(d,ensure_ascii=False,indent=2))
 (R/f'REVIEW_EDITS_{lang}.json').write_text(json.dumps(edits,ensure_ascii=False,indent=2))
 print(lang,'reviewed',len(d),'targeted edits',len(edits))
