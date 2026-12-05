import json
import shutil
import sys
from pathlib import Path

from publish_country import upload


ROOT = Path(__file__).parent


if __name__ == '__main__':
    language = sys.argv[1]
    config = json.loads((ROOT / 'PROJECT_CONFIG.json').read_text())
    for name in ('PACING_REVIEW.json', 'PENDING.json'):
        path = ROOT / 'audio' / language / name
        if path.exists():
            asset = ROOT / f'REVIEW_{language}_{name}'
            shutil.copyfile(path, asset)
            upload(config['release'], asset)
