import asyncio,hashlib,html,json,os,sys,time,unicodedata,wave
from pathlib import Path
ROOT=Path(__file__).parent
if (ROOT/'edge742').is_dir():sys.path.insert(0,str(ROOT/'edge742'))
sys.path.insert(0,str(ROOT/'vendor'))
import online_backend
import edge_tts.communicate,edge_tts.voices
for module in [edge_tts.communicate,edge_tts.voices]:
 if os.environ.get('SSL_CERT_FILE'):(getattr(module,'_SSL_CTX',None) or getattr(module,'SSL_CTX')).load_verify_locations(cafile=os.environ['SSL_CERT_FILE'])

def norm(text):return ''.join(c for c in unicodedata.normalize('NFKC',html.unescape(text)).casefold() if c.isalnum())

async def download(text,voice,output):
 import edge_tts,edge_tts.communicate,edge_tts.voices
 for module in [edge_tts.communicate,edge_tts.voices]:
  if os.environ.get('SSL_CERT_FILE'):(getattr(module,'_SSL_CTX',None) or getattr(module,'SSL_CTX')).load_verify_locations(cafile=os.environ['SSL_CERT_FILE'])
 words=[]
 speech=edge_tts.Communicate(text,voice,rate='+0%',volume='+0%',pitch='+0Hz',boundary='SentenceBoundary' if voice=='fi-FI-HarriNeural' else 'WordBoundary',proxy=os.environ.get('HTTPS_PROXY'),connect_timeout=20,receive_timeout=50)
 with Path(output).open('wb') as f:
  async for item in speech.stream():
   if item['type']=='audio':f.write(item['data'])
   elif item['type'] in ['WordBoundary','SentenceBoundary']:words.append(item)
 if not words or not Path(output).stat().st_size:raise RuntimeError('No complete audio returned')
 if norm(''.join(x['text'] for x in words))!=norm(text):raise RuntimeError('Provider metadata differs from complete requested text')
 Path(output).with_suffix('.words.json').write_text(json.dumps(words,ensure_ascii=False))

def render(text,voice,path,locale,attempts=4):
 path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
 sig=hashlib.sha256((text+'\0'+voice+'\0native-rate0-pitch0'+('\0sentence-boundary-v1' if voice=='fi-FI-HarriNeural' else '')).encode()).hexdigest();mp=path.with_suffix('.request.json')
 if path.exists() and mp.exists():
  m=json.loads(mp.read_text())
  if m['signature']==sig and m['sha256']==hashlib.sha256(path.read_bytes()).hexdigest():
   metadata=path.with_suffix('.edge.words.json')
   if metadata.exists() and norm(''.join(x['text'] for x in json.loads(metadata.read_text())))==norm(text):return m
 # Henri remains accepted by the synthesis service even when omitted from the current discovery list.
 # The exact requested ID was successfully probed; never substitute Yves or another voice.
 if voice=='fr-FR-HenriNeural':
  catalog=online_backend.get_catalog()
  if not any(v['ShortName']==voice for v in catalog):
   online_backend.CATALOG=catalog+[dict(ShortName=voice,Locale='fr-FR',Gender='Male',FriendlyName='Henri — exact requested ID, synthesis endpoint verified')]
 online_backend.download_audio=lambda *args:asyncio.wait_for(download(*args),80)
 for attempt in range(attempts):
  try:
   result=online_backend.handle(dict(op='render',language=locale,voice=voice,text=text,output=str(path)))
   words=path.with_suffix('.edge.words.json');assert words.exists()
   result.update(signature=sig,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),text_sha256=hashlib.sha256(text.encode()).hexdigest(),native_rate='+0%',pitch='+0Hz')
   mp.write_text(json.dumps(result,ensure_ascii=False,indent=2));return result
  except Exception as error:
   if getattr(error,'status',None) in [401,403,429]:raise
   print('EDGE_RETRY',voice,path.name,type(error).__name__,attempt+1,flush=True)
   if attempt+1==attempts:raise
   time.sleep([3,8,15,30][attempt])
