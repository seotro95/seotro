import json
import subprocess
from pathlib import Path


ROOT = Path(__file__).parent
PARENT_BRANCH = 'codex/mountain-stone-21m42s-20261203'


def api(path, payload=None, method=None):
    cmd = ['gh', 'api', 'repos/seotro95/seotro/' + path]
    if method:
        cmd += ['--method', method]
    if payload is None:
        return json.loads(subprocess.check_output(cmd))
    return json.loads(subprocess.check_output(
        cmd + ['--input', '-'], input=json.dumps(payload, ensure_ascii=False).encode(),
    ))


def main():
    config = json.loads((ROOT / 'PROJECT_CONFIG.json').read_text())
    branch = config['branch']
    prefix = config['source_prefix']
    parent = api('branches/' + PARENT_BRANCH)['commit']
    files = [
        'PROJECT_CONFIG.json', 'MASTER_EN.json', 'SCRIPT_EN_DRAFT.txt', 'translate_sentencewise.py',
        'fetch_madlad.py', 'MADLAD_REMOTE.json', 'MADLAD_MODEL_LOCK.json', 'VOICE_PROFILES_LOCKED.json',
        'VOICE_PROFILES_CURRENT.json', 'VOICE_PROFILES_ORIGINAL_REQUEST.json', 'PHAN_TICH_BAI_NGUON.txt',
        'NGUON_VA_KIEM_CHUNG.txt',
    ]
    entries = [
        dict(path=prefix + file, mode='100644', type='blob', content=(ROOT / file).read_text(encoding='utf-8'))
        for file in files
    ]
    entries.append(dict(
        path='.github/workflows/tibet-landscapes-20261203-translate.yml', mode='100644', type='blob',
        content=(ROOT / 'translate-workflow.yml').read_text(encoding='utf-8'),
    ))
    tree = api('git/trees', dict(base_tree=parent['commit']['tree']['sha'], tree=entries))
    commit = api('git/commits', dict(
        message='Start Tibet landscapes documentary at 20m42s with the locked seventeen-voice profile',
        tree=tree['sha'], parents=[parent['sha']],
    ))
    api('git/refs', dict(ref='refs/heads/' + branch, sha=commit['sha']))
    print('NEW_PROJECT_SAVED', commit['sha'])


if __name__ == '__main__':
    main()
