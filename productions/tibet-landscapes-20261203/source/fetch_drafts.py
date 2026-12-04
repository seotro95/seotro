import json,subprocess,pathlib,base64,concurrent.futures
c=json.load(open('PROJECT_CONFIG.json'));r=pathlib.Path('MT_DRAFTS');r.mkdir(exist_ok=True);ls=json.loads(subprocess.check_output(['gh','api','repos/seotro95/seotro/contents/'+c['source_prefix']+'MT_DRAFTS?ref='+c['branch']]))
def one(x):
 j=json.loads(subprocess.check_output(['gh','api','repos/seotro95/seotro/git/blobs/'+x['sha']]));b=base64.b64decode(j['content']);(r/x['name']).write_bytes(b);rows=json.loads(b);return x['name'],len(rows),sum(len(y['text'].split()) for y in rows)
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
 for a in ex.map(one,[x for x in ls if x['name'].endswith('.json') and len(x['name'])==7]):print(a)
