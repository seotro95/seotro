import base64
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from publish_country import validate_voice_report


ROOT = Path(__file__).parent
CHUNK_SIZE = 2_097_152


def main(language):
    config = json.loads((ROOT / 'PROJECT_CONFIG.json').read_text())
    profiles = json.loads((ROOT / 'VOICE_PROFILES_LOCKED.json').read_text())
    master = json.loads((ROOT / 'MASTER_EN.json').read_text())
    rows = master['paragraphs'] if language == 'en' else json.loads((ROOT / 'translations' / f'{language}.json').read_text())
    delivery = ROOT / 'delivery'
    report_path = delivery / 'REPORTS' / f'{language}.json'
    report = json.loads(report_path.read_text())
    assert report['language'] == language
    audio = delivery / report['filename']
    script = delivery / 'SCRIPTS' / f'SCRIPT_{language}.txt'
    validate_voice_report(config, profiles, master, rows, report, script, audio)

    entries = []
    parts = []
    size = 0
    with audio.open('rb') as data:
        while chunk := data.read(CHUNK_SIZE):
            payload = json.dumps(dict(content=base64.b64encode(chunk).decode(), encoding='base64'))
            blob = subprocess.check_output(
                ['gh', 'api', 'repos/seotro95/seotro/git/blobs', '--input', '-'], input=payload.encode(),
            )
            index = len(parts) + 1
            name = f'{language.upper()}_{index:03}.bin'
            path = config['source_prefix'] + 'master-parts/' + name
            entries.append(dict(path=path, mode='100644', type='blob', sha=json.loads(blob)['sha']))
            parts.append(dict(name=name, bytes=len(chunk), sha256=hashlib.sha256(chunk).hexdigest()))
            size += len(chunk)
            print('TRANSFER_PART_READY', language, index, flush=True)
    assert parts
    manifest = dict(filename=audio.name, bytes=size, sha256=report['sha256'], parts=parts)
    (ROOT / f'{language}-tree-entries.json').write_text(json.dumps(entries), encoding='utf-8')
    (ROOT / f'{language.upper()}_MASTER_TRANSFER.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    (ROOT / f'QA_{language}.json').write_bytes(report_path.read_bytes())
    (ROOT / f'SCRIPT_{language}.txt').write_bytes(script.read_bytes())
    print('VALIDATED_ORIGINAL_MASTER_TRANSFER_READY', language, size, flush=True)


if __name__ == '__main__':
    main(sys.argv[1])
