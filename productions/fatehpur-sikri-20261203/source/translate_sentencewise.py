import hashlib,json,sys,re,os,unicodedata
from pathlib import Path
import ctranslate2
from transformers import AutoTokenizer
R=Path(__file__).parent;D=R/'translations';D.mkdir(exist_ok=True);M=json.loads((R/'MASTER_EN.json').read_text());P=R/'runtime/madlad';tok=AutoTokenizer.from_pretrained(str(P),local_files_only=True);tr=ctranslate2.Translator(str(P),device='cpu',compute_type='int8',inter_threads=1,intra_threads=int(os.environ.get('MT_THREADS','4')))
VERSION='fatehpur-sentencewise-facts-v1'
def mt_source(t):
 table={'fifteen eighty-five':'1585','fifteen eighty-two':'1582','fifteen eighty':'1580','fifteen seventy-five':'1575','fifteen seventy-two':'1572','fifteen seventy-one':'1571','fifteen sixty-nine':'1569','nineteen eighty-six':'1986','fifteen seventies':'1570s','sixteenth century':'16th century','seventeenth-century':'17th-century','sixteenth-century':'16th-century'}
 for a,b in sorted(table.items(),key=lambda x:-len(x[0])):t=t.replace(a,b)
 t=t.replace('Akbar\'s court','Akbar\'s imperial court').replace('the court','the imperial court').replace('a court','an imperial court').replace('palace courts','palace courtyards').replace('empty court','empty courtyard').replace('open court','open courtyard').replace('public court','public courtyard')
 return t
def numbers(t):
 t=''.join(str(unicodedata.digit(c)) if c.isdigit() else c for c in t);return sorted(set(re.findall(r'\d{2,}',t)))
for lang in sys.argv[1:]:
 assert '<2'+lang+'>' in tok.get_vocab(),lang
 out=[]
 for r in M['paragraphs']:
  fp=D/f'checked-{lang}-{r["id"]:03}.json';signature=hashlib.sha256((r['text']+VERSION).encode()).hexdigest()
  if fp.exists():
   j=json.loads(fp.read_text())
   if j.get('mt_input_signature')==signature:out.append(j);continue
  sentences=re.split(r'(?<=[.!?])\s+',r['text']);inputs=[mt_source(s) for s in sentences]
  res=tr.translate_batch([tok.convert_ids_to_tokens(tok('<2'+lang+'> '+s).input_ids) for s in inputs],beam_size=3,max_decoding_length=384,max_input_length=512)
  texts=[tok.decode(tok.convert_tokens_to_ids(x.hypotheses[0]),skip_special_tokens=True).strip() for x in res];assert all(texts) and all(len(x.hypotheses[0])<384 for x in res),(lang,r['id'])
  text=' '.join(texts);expected=numbers(' '.join(inputs));seen=numbers(text)
  row=dict(id=r['id'],section=r['section'],paragraph=r['paragraph'],text=text,source_sha256=hashlib.sha256(r['text'].encode()).hexdigest(),provider='MADLAD-400 3B CT2 int8, sentencewise, numeric and terminology preprocessing',mt_input_signature=signature,editorial_reviewed=False,numeric_expected=expected,numeric_seen=seen,numeric_review_required=not set(expected).issubset(seen),sentence_pairs=[dict(source=s,mt_input=inp,translation=t) for s,inp,t in zip(sentences,inputs,texts)])
  fp.write_text(json.dumps(row,ensure_ascii=False,indent=2));out.append(row);print('DRAFT_PARAGRAPH_COMPLETE',lang,r['id'],flush=True)
 (D/f'{lang}.json').write_text(json.dumps(out,ensure_ascii=False,indent=2));print('FULL_TRANSLATION_DRAFT_COMPLETE',lang,len(out),flush=True)
