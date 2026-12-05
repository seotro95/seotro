import hashlib
import json
import subprocess
import sys
from pathlib import Path

from build_english_audio import SAMPLE_RATE, sha256_file, verify_mp3
from render_country import SLUG


ROOT = Path(__file__).parent


def validate_voice_report(config, profiles, master, script_rows, report, script, audio):
    language = report['language']
    profile = next(item for item in profiles['profiles'] if item['language'] == language)
    assert report['status'] == 'passed' and report['pitch_shift_applied'] is False, language
    assert report['voice_id'] == profile['voice_id'] and report['backend_language'] == profile['backend_language'], language
    assert report['fixed_tempo'] == profile['fixed_tempo'], language
    assert report['source_backend_commit'] == profiles['source_commit'], language
    assert report['target_seconds'] == config['target_seconds'] == master['target_seconds'], language
    assert report['frames_at_48000'] == config['frames_48000'] == config['target_seconds'] * SAMPLE_RATE, language
    assert report['filename'] == audio.name == f'{config["base_name"]}_{SLUG[language]}.mp3', language
    assert sha256_file(audio) == report['sha256'] and sha256_file(script) == report['script_sha256'], language
    assert script.read_text(encoding='utf-8') == '\n\n'.join(row['text'] for row in script_rows) + '\n', language

    plans = report['paragraphs']
    assert len(plans) == len(script_rows) == len(master['paragraphs']) == 40, language
    chapter_ends = {}
    chapter_end = 0
    for section in master['sections']:
        chapter_end += section['target_seconds'] * SAMPLE_RATE
        chapter_ends[section['paragraph_ids'][-1]] = chapter_end

    cursor = 0
    fixed = profile['fixed_tempo']
    for source, row, plan in zip(master['paragraphs'], script_rows, plans):
        assert source['id'] == row['id'] == plan['id'] and source['section'] == row['section'] == plan['section'], language
        start = round(plan['start'] * SAMPLE_RATE)
        end = round(plan['end'] * SAMPLE_RATE)
        assert start == cursor and end > start, (language, row['id'])
        if row['id'] in chapter_ends:
            assert end == chapter_ends[row['id']], (language, row['id'])
        source_digest = hashlib.sha256(source['text'].encode()).hexdigest()
        text_digest = hashlib.sha256(row['text'].encode()).hexdigest()
        if language != 'en':
            assert row.get('editorial_reviewed') and row['source_sha256'] == source_digest, (language, row['id'])
        assert source_digest == plan['source_sha256'] and text_digest == plan['translated_text_sha256'], (language, row['id'])
        assert .55 <= plan['tempo'] <= 1.65 and (fixed is None or plan['tempo'] == fixed), (language, row['id'])
        cursor = end
    assert cursor == config['frames_48000'], language


def upload(tag, path):
    subprocess.run(['gh', 'release', 'upload', tag, str(path), '--repo', 'seotro95/seotro', '--clobber'], check=True)


def assemble_master(root, manifest, audio):
    assert manifest['filename'] == audio.name
    temp = audio.with_suffix('.mp3.partial')
    try:
        with temp.open('wb') as output:
            for part in manifest['parts']:
                data = (root / 'master-parts' / part['name']).read_bytes()
                assert len(data) == part['bytes'] and hashlib.sha256(data).hexdigest() == part['sha256']
                output.write(data)
        assert temp.stat().st_size == manifest['bytes'] and sha256_file(temp) == manifest['sha256']
        temp.replace(audio)
    finally:
        temp.unlink(missing_ok=True)


def main(language, transfer=False):
    delivery = ROOT / 'delivery'
    delivery.mkdir(exist_ok=True)
    config = json.loads((ROOT / 'PROJECT_CONFIG.json').read_text())
    profiles = json.loads((ROOT / 'VOICE_PROFILES_LOCKED.json').read_text())
    master = json.loads((ROOT / 'MASTER_EN.json').read_text())
    qa = ROOT / f'QA_{language}.json'
    report_path = qa if transfer else delivery / 'REPORTS' / f'{language}.json'
    report = json.loads(report_path.read_text())
    assert report['language'] == language
    translations = ROOT / ('reviewed-translations' if transfer else 'translations')
    rows = json.loads((translations / f'{language}.json').read_text())
    audio = delivery / report['filename']
    script_directory = ROOT if transfer else delivery / 'SCRIPTS'
    script = script_directory / f'SCRIPT_{language}.txt'
    if transfer:
        manifest = json.loads((ROOT / f'{language.upper()}_MASTER_TRANSFER.json').read_text())
        assemble_master(ROOT, manifest, audio)
    validate_voice_report(config, profiles, master, rows, report, script, audio)
    verify_mp3(audio, config['frames_48000'], delivery / f'decode_{language}.wav')
    if not transfer:
        qa.write_bytes(report_path.read_bytes())
    for path in (audio, script, qa):
        upload(config['release'], path)
    for name in ('PACING_REVIEW.json', 'PENDING.json'):
        (ROOT / 'audio' / language / name).unlink(missing_ok=True)
    print('COUNTRY_VERIFIED_PUBLISHED', language, report['voice_id'], report['target_seconds'])


if __name__ == '__main__':
    main(sys.argv[1], transfer='--transfer' in sys.argv[2:])
