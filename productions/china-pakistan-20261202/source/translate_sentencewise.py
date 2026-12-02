import hashlib,json,sys,re,os,time,unicodedata
from pathlib import Path
import ctranslate2
from transformers import AutoTokenizer
R=Path(__file__).parent; D=R/'translations';D.mkdir(exist_ok=True)
M=json.loads((R/'MASTER_EN.json').read_text());tok=AutoTokenizer.from_pretrained(str(R/'runtime/madlad'),local_files_only=True)
tr=ctranslate2.Translator(str(R/'runtime/madlad'),device='cpu',compute_type='int8',inter_threads=1,intra_threads=4)
# Sentence-level translation prevents paragraph decoder omission; exact supported language tags.
for lang in sys.argv[1:]:
 assert tok.convert_tokens_to_ids('<2'+lang+'>')!=tok.unk_token_id
 out=[]
 for r in M['paragraphs']:
  cache=D/f'sentencewise-{lang}-{r["id"]:03}.json'
  if cache.exists():out.append(json.loads(cache.read_text()));continue
  sentences=re.split(r'(?<=[.!?])\s+',r['text'])
  res=tr.translate_batch([tok.convert_ids_to_tokens(tok('<2'+lang+'> '+s).input_ids) for s in sentences],beam_size=3,max_decoding_length=384)
  texts=[tok.decode(tok.convert_tokens_to_ids(x.hypotheses[0]),skip_special_tokens=True).strip() for x in res]
  assert all(texts) and all(len(x.hypotheses[0])<384 for x in res)
  row=dict(id=r['id'],section=r['section'],paragraph=r['paragraph'],text=' '.join(texts),source_sha256=hashlib.sha256(r['text'].encode()).hexdigest(),provider='MADLAD sentencewise revision fd0b557',editorial_reviewed=False,sentence_pairs=list(zip(sentences,texts)))
  cache.write_text(json.dumps(row,ensure_ascii=False,indent=2));out.append(row);print('SENTENCE_DRAFT',lang,r['id'],flush=True)
 (D/f'{lang}.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
