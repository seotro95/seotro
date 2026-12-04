import json

from start_project import ROOT, api


def main():
    config = json.loads((ROOT / 'PROJECT_CONFIG.json').read_text())
    branch = config['branch']
    prefix = config['source_prefix']
    files = [
        'finalize_17_voices.py', 'publish_country.py', 'render_country.py', 'build_english_audio.py',
        'build_documents.py', 'VOICE_PROFILES_LOCKED.json', 'VOICE_PROFILES_CURRENT.json', 'PROJECT_CONFIG.json',
        'prepare_script.py','render_english.py','transfer_local_voice.py','start_project.py','commit_project.py',
        'commit_voices.py','commit_finalizer.py','fetch_drafts.py','collect_available.py','publish_docs.py',
        'translate_sentencewise.py','fetch_madlad.py','edge_transport.py','edge_transport_verified.py',
        'render_fi_local.py','publish_initial.py','publish_review.py','QUY_TRINH_TIEP_TUC.txt',
    ]
    entries = [
        dict(path=prefix + name, mode='100644', type='blob', content=(ROOT / name).read_text(encoding='utf-8'))
        for name in files
    ]
    entries.append(dict(
        path='.github/workflows/tibet-landscapes-20261203-finalize.yml', mode='100644', type='blob',
        content=(ROOT / 'finalize-workflow.yml').read_text(encoding='utf-8'),
    ))
    head = api('branches/' + branch)['commit']
    tree = api('git/trees', dict(base_tree=head['commit']['tree']['sha'], tree=entries))
    commit = api('git/commits', dict(
        message='Prepare full Tibet landscapes seventeen-voice audit and release packages',
        tree=tree['sha'], parents=[head['sha']],
    ))
    api('git/refs/heads/' + branch, dict(sha=commit['sha'], force=False), method='PATCH')
    print('FINALIZER_SAVED', commit['sha'])


if __name__ == '__main__':
    main()
