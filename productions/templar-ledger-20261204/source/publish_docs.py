import json
import subprocess
import sys
from pathlib import Path

from publish_country import upload


ROOT = Path(__file__).parent


def main():
    config = json.loads((ROOT / 'PROJECT_CONFIG.json').read_text())
    minutes, seconds = divmod(config['target_seconds'], 60)
    basename = config['base_name']
    prompt_files = config['prompt_txt_count']
    subprocess.run([sys.executable, str(ROOT / 'build_documents.py')], check=True)
    assets = (
        f'{basename}_{prompt_files}_TXT_PROMPTS.zip',
        f'{basename}_TAI_LIEU_{minutes}m{seconds:02}s.zip',
        'DOCUMENT_QA.json',
    )
    for name in assets:
        upload(config['release'], ROOT / 'delivery' / name)
    print('PRODUCTION_DOCUMENTS_PUBLISHED', prompt_files)


if __name__ == '__main__':
    main()
