import json,pathlib
R=pathlib.Path('.')
fix={
'de':{'verlassenes Kapital':'verlassene Hauptstadt','Sohn des Kaisers Salim':'Sohn des Kaisers, Salim,','öffentlichen Publikumsbereich':'Bereich für öffentliche Audienzen','Geschnitzte Klammern':'Geschnitzte Konsolen','geschnitzte Klammern':'geschnitzte Konsolen'},
'it':{'Uno pannello traforato di pietra forato':'Un pannello di pietra traforato','figlio dell\'imperatore Salim':'figlio dell\'imperatore, Salim,','Nell’area del pubblico':'Nell’area delle udienze pubbliche'},
'nl':{'Een doorboorde stenen scherm':'Een opengewerkt stenen scherm','zoon van de keizer Salim':'zoon van de keizer, Salim,'},
'pl':{'sąsiednie boiska':'sąsiednie dziedzińce','Przebity kamienny ekran':'Ażurowa kamienna przegroda','syn cesarza Salim':'syn cesarza, Salim,'},
'sv':{'angränsande domstolar':'angränsande innergårdar','Skärmar ockuperade en gång vissa öppningar':'Genombrutna skärmväggar täckte tidigare vissa öppningar'},
'da':{'En gennemboret sten skærm':'En gennembrudt stenskærm'},
'no':{'nabodomstolene':'de tilstøtende gårdsplassene','En gjennomboret stein skjerm':'En gjennombrutt steinskjerm'},
'cs':{'Proražená kamenná mříž':'Prolamovaná kamenná mříž'}
}
for l,mp in fix.items():
 p=R/'translations'/f'{l}.json';d=json.load(open(p));n=0
 for x in d:
  old=x['text']
  for a,b in mp.items():x['text']=x['text'].replace(a,b)
  n+=old!=x['text']
 p.write_text(json.dumps(d,ensure_ascii=False,indent=2));print(l,n)
