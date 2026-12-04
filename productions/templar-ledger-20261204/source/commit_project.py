import json

from start_project import ROOT, api


def main():
    config = json.loads((ROOT / 'PROJECT_CONFIG.json').read_text())
    branch = config['branch']
    prefix = config['source_prefix']
    head = api('branches/' + branch)['commit']
    entries = json.loads((ROOT / 'en-tree-entries.json').read_text())
    files = [
        'PROJECT_CONFIG.json', 'CONTINUE_HERE.txt', 'MASTER_EN.json', 'SCRIPT_EN_DRAFT.txt', 'EN_TIMELINE.json',
        'EN_MASTER_TRANSFER.json', 'QA_en.json', 'SCRIPT_en.txt', 'build_documents.py', 'build_english_audio.py',
        'render_english.py', 'prepare_script.py', 'publish_initial.py', 'publish_country.py', 'render_country.py',
        'edge_transport.py', 'edge_transport_verified.py', 'VOICE_PROFILES_LOCKED.json', 'VOICE_PROFILES_CURRENT.json',
        'scene_plan.txt', 'PHAN_TICH_BAI_NGUON.txt', 'NGUON_VA_KIEM_CHUNG.txt', 'HUONG_DAN_DUNG.txt',
        '5_TIEU_DE_VA_THUMBNAIL.txt', 'translate_sentencewise.py', 'RESEARCH_PROPERTY_AND_TRIAL.txt', 'RESEARCH_ECONOMY_AND_FLEET.txt', 'QUY_TRINH_TIEP_TUC.txt', 'BAI_NGUON.txt',
    ]
    for name in files:
        entries.append(dict(path=prefix + name, mode='100644', type='blob', content=(ROOT / name).read_text(encoding='utf-8')))
    for path in (ROOT / 'vendor').iterdir():
        if path.is_file() and path.suffix in ('.py', '.json', '.txt'):
            entries.append(dict(path=prefix + 'vendor/' + path.name, mode='100644', type='blob', content=path.read_text(encoding='utf-8')))
    entries.append(dict(
        path='.github/workflows/templar-ledger-20261204-publish-initial.yml', mode='100644', type='blob',
        content=(ROOT / 'publish-initial-workflow.yml').read_text(encoding='utf-8'),
    ))
    tree = api('git/trees', dict(base_tree=head['commit']['tree']['sha'], tree=entries))
    commit = api('git/commits', dict(
        message='Publish verified Templar ledger English master and 134 scene prompts',
        tree=tree['sha'], parents=[head['sha']],
    ))
    api('git/refs/heads/' + branch, dict(sha=commit['sha'], force=False), method='PATCH')
    print('PROJECT_ARTIFACTS_SAVED', commit['sha'])


if __name__ == '__main__':
    main()
