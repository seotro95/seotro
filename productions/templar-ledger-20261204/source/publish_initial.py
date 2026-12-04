import json
import subprocess
import sys
from pathlib import Path

from build_english_audio import verify_mp3
from publish_country import assemble_master, upload, validate_voice_report


ROOT = Path(__file__).parent


def main():
    config = json.loads((ROOT / 'PROJECT_CONFIG.json').read_text())
    profiles = json.loads((ROOT / 'VOICE_PROFILES_LOCKED.json').read_text())
    master = json.loads((ROOT / 'MASTER_EN.json').read_text())
    manifest = json.loads((ROOT / 'EN_MASTER_TRANSFER.json').read_text())
    report_path = ROOT / 'QA_en.json'
    report = json.loads(report_path.read_text())
    delivery = ROOT / 'delivery'
    delivery.mkdir(exist_ok=True)
    audio = delivery / manifest['filename']
    script = ROOT / 'SCRIPT_en.txt'
    assemble_master(ROOT, manifest, audio)
    validate_voice_report(config, profiles, master, master['paragraphs'], report, script, audio)
    verify_mp3(audio, config['frames_48000'], delivery / 'decode_en.wav')

    subprocess.run([sys.executable, str(ROOT / 'build_documents.py')], check=True)
    minutes, seconds = divmod(config['target_seconds'], 60)
    timed_script = delivery / f'KICH_BAN_EN_{minutes}m{seconds:02}s.txt'
    assert timed_script.read_bytes() == script.read_bytes()
    state = dict(
        stage='english_and_documents_ready', target_seconds=config['target_seconds'],
        voices_requested=config['voice_count_requested'], voices_completed=['en'], translations_in_progress=True,
        english_fixed_tempo=report['fixed_tempo'], english_sha256=manifest['sha256'],
        english_master_transferred_without_regeneration=True,
    )
    (delivery / 'RELEASE_STATE.json').write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding='utf-8')
    production_assets = [
        path for path in delivery.iterdir()
        if path.is_file() and path.suffix in ('.mp3', '.txt', '.json', '.srt', '.zip', '.csv')
    ]
    assets = production_assets + list((delivery / 'VIDEO_PROMPTS').glob('*.txt')) + [script, report_path]
    for path in assets:
        upload(config['release'], path)
        print('PUBLISHED_INITIAL', path.name, flush=True)
    print('INITIAL_ENGLISH_AND_DOCUMENTS_VERIFIED', flush=True)


if __name__ == '__main__':
    main()
