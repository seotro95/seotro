import json,subprocess,sys
from pathlib import Path
R=Path(__file__).parent;C=json.load(open(R/'PROJECT_CONFIG.json'))
subprocess.run([sys.executable,str(R/'build_documents.py')],check=True)
for name in ['TIBET_LANDSCAPES_13_TXT_PROMPTS.zip','TIBET_LANDSCAPES_TAI_LIEU_20m42s.zip','DOCUMENT_QA.json']:
 subprocess.run(['gh','release','upload',C['release'],str(R/'delivery'/name),'--repo','seotro95/seotro','--clobber'],check=True)
print('CORRECT_THIRTEEN_TXT_PACK_PUBLISHED')
