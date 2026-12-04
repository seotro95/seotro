import hashlib,json,sys,re,os,unicodedata
from pathlib import Path
import ctranslate2
from transformers import AutoTokenizer
R=Path(__file__).parent;D=R/'translations';D.mkdir(exist_ok=True);M=json.loads((R/'MASTER_EN.json').read_text());P=R/'runtime/madlad';tok=AutoTokenizer.from_pretrained(str(P),local_files_only=True);tr=ctranslate2.Translator(str(P),device='cpu',compute_type='int8',inter_threads=1,intra_threads=int(os.environ.get('MT_THREADS','4')))
VERSION='underground-worlds-sentencewise-v1'
REVISION=json.loads((R/'MADLAD_MODEL_LOCK.json').read_text())['revision']
def mt_source(t):
 table={
  'eleven nineteen':'1119', 'eleven twenty':'1120', 'eleven twenty-nine':'1129',
  'eleven thirty-nine':'1139', 'eleven eighty-seven':'1187', 'twelve ninety-one':'1291',
  'thirteen oh seven':'1307', 'thirteen hundred and seven':'1307',
  'thirteen hundred seven':'1307', 'thirteen oh eight':'1308', 'thirteen eleven':'1311',
  'thirteen twelve':'1312', 'thirteen fourteen':'1314',
  'twelfth century':'12th century', 'thirteenth century':'13th century', 'fourteenth century':'14th century',
 }
 for words,digits in table.items():
  t=re.sub(r'\b'+re.escape(words)+r'\b',digits,t,flags=re.IGNORECASE)
 return t
def numbers(t):
 t=''.join(str(unicodedata.digit(c)) if c.isdigit() else c for c in t);return sorted(set(re.findall(r'\d{2,}',t)))
for lang in sys.argv[1:]:
 assert '<2'+lang+'>' in tok.get_vocab(),lang
 out=[]
 for r in M['paragraphs']:
  fp=D/f'checked-{lang}-{r["id"]:03}.json'
  signature=hashlib.sha256('\0'.join((r['text'],VERSION,REVISION,lang)).encode()).hexdigest()
  source_sha=hashlib.sha256(r['text'].encode()).hexdigest()
  sentences=re.split(r'(?<=[.!?])\s+',r['text'])
  inputs=[mt_source(s) for s in sentences]
  if fp.exists():
   try:
    cached=json.loads(fp.read_text())
    pairs=cached['sentence_pairs']
    if (cached['mt_input_signature']==signature and cached['source_sha256']==source_sha
        and all(cached[key]==r[key] for key in ('id','section','paragraph'))
        and [part['source'] for part in pairs]==sentences and [part['mt_input'] for part in pairs]==inputs
        and all(part['translation'].strip() for part in pairs)
        and ' '.join(part['translation'] for part in pairs)==cached['text']):
     out.append(cached)
     continue
   except (ValueError,KeyError,TypeError,AttributeError):
    pass
  res=tr.translate_batch([tok.convert_ids_to_tokens(tok('<2'+lang+'> '+s).input_ids) for s in inputs],beam_size=3,max_decoding_length=384,max_input_length=512)
  texts=[tok.decode(tok.convert_tokens_to_ids(x.hypotheses[0]),skip_special_tokens=True).strip() for x in res];assert all(texts) and all(len(x.hypotheses[0])<384 for x in res),(lang,r['id'])
  text=' '.join(texts);expected=numbers(' '.join(inputs));seen=numbers(text)
  row=dict(id=r['id'],section=r['section'],paragraph=r['paragraph'],text=text,source_sha256=source_sha,provider='MADLAD-400 3B CT2 int8, sentencewise, numeric and terminology preprocessing',mt_input_signature=signature,editorial_reviewed=False,numeric_expected=expected,numeric_seen=seen,numeric_review_required=not set(expected).issubset(seen),sentence_pairs=[dict(source=s,mt_input=inp,translation=t) for s,inp,t in zip(sentences,inputs,texts)])
  fp.write_text(json.dumps(row,ensure_ascii=False,indent=2));out.append(row);print('DRAFT_PARAGRAPH_COMPLETE',lang,r['id'],flush=True)
 (D/f'{lang}.json').write_text(json.dumps(out,ensure_ascii=False,indent=2));print('FULL_TRANSLATION_DRAFT_COMPLETE',lang,len(out),flush=True)
