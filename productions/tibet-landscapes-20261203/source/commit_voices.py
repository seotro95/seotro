import hashlib
import json
import sys

from start_project import ROOT, api


def main(transfer_languages):
    config = json.loads((ROOT / 'PROJECT_CONFIG.json').read_text())
    branch = config['branch']
    prefix = config['source_prefix']
    head = api('branches/' + branch)['commit']
    master = json.loads((ROOT / 'MASTER_EN.json').read_text())['paragraphs']
    profiles = json.loads((ROOT / 'VOICE_PROFILES_LOCKED.json').read_text())['profiles']
    entries = []
    files = [
        'prepare_script.py', 'build_english_audio.py', 'render_country.py', 'render_fi_local.py',
        'publish_country.py', 'publish_review.py', 'edge_transport.py', 'edge_transport_verified.py', 'transfer_local_voice.py',
        'VOICE_PROFILES_LOCKED.json', 'VOICE_PROFILES_CURRENT.json', 'VOICE_PROFILES_ORIGINAL_REQUEST.json',
        'PROJECT_CONFIG.json',
    ]
    reviewed = set()
    for language in sorted({profile['language'] for profile in profiles} - {'en'}):
        path = ROOT / 'translations' / f'{language}.json'
        if not path.exists():
            continue
        rows = json.loads(path.read_text())
        if len(rows) != len(master) or not all(row.get('editorial_reviewed') for row in rows):
            continue
        for source, row in zip(master, rows):
            assert source['id'] == row['id'] and source['section'] == row['section'], language
            assert hashlib.sha256(source['text'].encode()).hexdigest() == row['source_sha256'], (language, row['id'])
        entries.append(dict(path=prefix + 'reviewed-translations/' + path.name, mode='100644', type='blob', content=path.read_text()))
        reviewed.add(language)
    assert reviewed and set(transfer_languages) <= reviewed
    for language in dict.fromkeys(transfer_languages):
        files.extend((f'{language.upper()}_MASTER_TRANSFER.json', f'QA_{language}.json', f'SCRIPT_{language}.txt'))
        coverage = ROOT / f'{language.upper()}_PROVIDER_TEXT_COVERAGE.json'
        if coverage.exists():files.append(coverage.name)
        entries.extend(json.loads((ROOT / f'{language}-tree-entries.json').read_text()))
        if language in ('fi', 'vi'):
            entries.append(dict(
                path=f'.github/workflows/tibet-landscapes-20261203-publish-{language}.yml', mode='100644', type='blob',
                content=(ROOT / f'publish-{language}-workflow.yml').read_text(encoding='utf-8'),
            ))
    files.extend(path.name for path in sorted(ROOT.glob('EDITORIAL_*.txt')))
    for name in files:
        entries.append(dict(path=prefix + name, mode='100644', type='blob', content=(ROOT / name).read_text(encoding='utf-8')))
    if reviewed - set(transfer_languages):
        entries.append(dict(
            path='.github/workflows/tibet-landscapes-20261203-voices.yml', mode='100644', type='blob',
            content=(ROOT / 'voices-workflow.yml').read_text(encoding='utf-8'),
        ))
    tree = api('git/trees', dict(base_tree=head['commit']['tree']['sha'], tree=entries))
    commit = api('git/commits', dict(
        message='Save reviewed Tibet landscapes scripts for the locked voice profiles',
        tree=tree['sha'], parents=[head['sha']],
    ))
    api('git/refs/heads/' + branch, dict(sha=commit['sha'], force=False), method='PATCH')
    print('REVIEWED_VOICES_SAVED', commit['sha'])


if __name__ == '__main__':
    main(sys.argv[1:])
