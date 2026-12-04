import base64
import concurrent.futures
import json
from urllib.parse import urlencode

from collect_available import is_complete_draft, read_source_paragraphs
from start_project import ROOT, api


def main():
    config = json.loads((ROOT / 'PROJECT_CONFIG.json').read_text())
    profiles = json.loads((ROOT / 'VOICE_PROFILES_LOCKED.json').read_text())
    expected = {f'{profile["language"]}.json' for profile in profiles['profiles'] if profile['language'] != 'en'}
    source = read_source_paragraphs(ROOT)
    query = urlencode({'ref': config['branch']})
    entries = api(f'contents/{config["source_prefix"]}MT_DRAFTS?{query}')
    destination = ROOT / 'MT_DRAFTS'
    destination.mkdir(exist_ok=True)

    def fetch(entry):
        filename = entry['name']
        blob = api(f'git/blobs/{entry["sha"]}')
        assert blob['encoding'] == 'base64', filename
        payload = base64.b64decode(blob['content'])
        if not is_complete_draft(payload, source):
            return ('SKIPPED_INCOMPLETE_OR_STALE', filename)
        (destination / filename).write_bytes(payload)
        rows = json.loads(payload)
        return ('DRAFT_READY', filename, len(rows), sum(len(row['text'].split()) for row in rows))

    drafts = [entry for entry in entries if entry['type'] == 'file' and entry['name'] in expected]
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        for result in pool.map(fetch, drafts):
            print(*result)


if __name__ == '__main__':
    main()
