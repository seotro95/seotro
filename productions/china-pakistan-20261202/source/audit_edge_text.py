import json,html,unicodedata,hashlib,subprocess
from pathlib import Path
R=Path(__file__).parent;D=R/'edge_text_audit';D.mkdir(exist_ok=True)
def norm(t):return ''.join(c for c in unicodedata.normalize('NFKC',html.unescape(t)).casefold() if c.isalnum())
report=[]
for l in ['es','fr','pt']:
 subprocess.run(['gh','release','download','china-pakistan-20m42s-20261202','--repo','seotro95/seotro','--pattern','QA_'+l+'.json','--dir',str(D),'--clobber'],check=True)
 q=json.loads((D/('QA_'+l+'.json')).read_text());rows=json.loads((R/'reviewed-translations'/f'{l}.json').read_text())
 for r in rows:
  p=R/'audio'/l/f'raw-{r["id"]:03}-01.wav';m=json.loads(p.with_suffix('.request.json').read_text());w=json.loads(p.with_suffix('.edge.words.json').read_text());rawnorm=norm(''.join(x['text'] for x in w));want=norm(r['text']);expected=next(x for x in q['paragraphs'] if x['id']==r['id'])['translated_text_sha256'];sha=hashlib.sha256(r['text'].encode()).hexdigest()
  report.append(dict(language=l,id=r['id'],released_script_hash_matches=sha==expected,cache_script_hash_matches=m['text_sha256']==expected,provider_metadata_complete=rawnorm==want,source_chars=len(want),provider_chars=len(rawnorm)))
p=R/'AUDIT_EDGE_TEXT_COMPLETENESS.json';p.write_text(json.dumps(report,ensure_ascii=False,indent=2));assert all(r['released_script_hash_matches'] and r['cache_script_hash_matches'] and r['provider_metadata_complete'] for r in report),[(r['language'],r['id']) for r in report if not all(r[k] for k in ['released_script_hash_matches','cache_script_hash_matches','provider_metadata_complete'])]
print('EDGE_ALL_120_PARAGRAPHS_COMPLETE')
