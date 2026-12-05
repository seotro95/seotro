import hashlib
import json
import shutil
import subprocess
import wave
from pathlib import Path


ROOT = Path(__file__).parent
SAMPLE_RATE = 48000
ENGLISH_SLUG = 'My_Tieng_Anh'


def ffmpeg(args):
    exe = shutil.which('ffmpeg') or __import__('imageio_ffmpeg').get_ffmpeg_exe()
    subprocess.run([exe, '-v', 'error', '-xerror', '-nostdin', '-y', *map(str, args)], check=True)


def audio_frames(path):
    with wave.open(str(path)) as wav:
        assert wav.getframerate() == SAMPLE_RATE and wav.getnchannels() == 1, path
        return wav.getnframes()


def sha256_file(path):
    with path.open('rb') as file:
        return hashlib.file_digest(file, 'sha256').hexdigest()


def verify_mp3(path, expected_frames, decoded):
    try:
        ffmpeg(['-i', path, '-c:a', 'pcm_s16le', decoded])
        assert audio_frames(decoded) == expected_frames, path
    finally:
        decoded.unlink(missing_ok=True)


def main():
    config = json.loads((ROOT / 'PROJECT_CONFIG.json').read_text())
    master = json.loads((ROOT / 'MASTER_EN.json').read_text())
    profiles = json.loads((ROOT / 'VOICE_PROFILES_LOCKED.json').read_text())
    profile = next(item for item in profiles['profiles'] if item['language'] == 'en')
    tempo = profile['fixed_tempo']
    assert master['target_seconds'] == config['target_seconds']
    assert master['voice'] == profile['voice_id'] and master['fixed_tempo'] == tempo == 0.98

    source = ROOT / 'audio' / 'en'
    delivery = ROOT / 'delivery'
    delivery.mkdir(exist_ok=True)
    records = []
    prepared = []
    cursor = 0
    for section in master['sections']:
        group = [row for row in master['paragraphs'] if row['section'] == section['id']]
        assert [row['id'] for row in group] == section['paragraph_ids']
        spoken = []
        for row in group:
            stem = f'{row["id"]:03}'
            raw = source / 'raw' / f'{stem}.wav'
            request = json.loads(raw.with_suffix('.request.json').read_text())
            assert request['text_sha256'] == hashlib.sha256(row['text'].encode()).hexdigest(), stem
            assert request['sha256'] == sha256_file(raw), stem
            assert request['signature'] == hashlib.sha256(
                (row['text'] + '\0' + profile['voice_id'] + '\0native-rate0-pitch0').encode()
            ).hexdigest(), stem
            stretched = source / f'stretched-{stem}.wav'
            ffmpeg(['-i', raw, '-af', f'atempo={tempo}', '-ar', SAMPLE_RATE, '-ac', 1, '-c:a', 'pcm_s16le', stretched])
            spoken.append((row, stretched, audio_frames(stretched)))

        gap = section['target_seconds'] * SAMPLE_RATE - sum(frames for _, _, frames in spoken)
        assert 0 <= gap < len(group) * 2.5 * SAMPLE_RATE, (
            'English pacing needs editorial review', section['id'], round(gap / SAMPLE_RATE, 3),
        )
        pause, remainder = divmod(gap, len(group))
        for index, (row, stretched, spoken_frames) in enumerate(spoken):
            stem = f'{row["id"]:03}'
            padding = pause + (index < remainder)
            frames = spoken_frames + padding
            dest = source / f'prepared-{stem}.wav'
            ffmpeg(['-i', stretched, '-af', f'apad=whole_len={frames}', '-c:a', 'pcm_s16le', dest])
            assert audio_frames(dest) == frames
            prepared.append(dest)

            start = cursor / SAMPLE_RATE
            cursor += frames
            end = cursor / SAMPLE_RATE
            raw_words = json.loads((source / 'raw' / f'{stem}.edge.words.json').read_text())
            words = [
                dict(text=word['text'], start=start + word['offset'] / 1e7 / tempo,
                     end=start + (word['offset'] + word['duration']) / 1e7 / tempo)
                for word in raw_words
            ]
            assert words and words[-1]['end'] <= end + 1 / SAMPLE_RATE, (stem, end)
            records.append(dict(
                **row, start=start, end=end, native_speed_factor=tempo,
                speech_seconds=spoken_frames / SAMPLE_RATE, added_pause=padding / SAMPLE_RATE, words=words,
            ))
            stretched.unlink()

    assert len(records) == 40 and cursor == config['frames_48000'] == config['target_seconds'] * SAMPLE_RATE
    concat = source / 'concat.txt'
    concat.write_text(''.join(f"file '{path.resolve()}'\n" for path in prepared))
    wav = delivery / f'{config["base_name"]}_{ENGLISH_SLUG}.wav'
    mp3 = wav.with_suffix('.mp3')
    ffmpeg(['-f', 'concat', '-safe', 0, '-i', concat, '-af', 'loudnorm=I=-19:TP=-2:LRA=8',
            '-ar', SAMPLE_RATE, '-ac', 1, '-c:a', 'pcm_s16le', wav])
    assert audio_frames(wav) == cursor
    ffmpeg(['-i', wav, '-c:a', 'libmp3lame', '-b:a', '128k', mp3])
    verify_mp3(mp3, cursor, source / 'decode.wav')
    timeline = dict(target_seconds=config['target_seconds'], tempo=tempo, paragraphs=records)
    (ROOT / 'EN_TIMELINE.json').write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding='utf-8')

    for name in ('SCRIPTS', 'REPORTS'):
        (delivery / name).mkdir(exist_ok=True)
    script = delivery / 'SCRIPTS' / 'SCRIPT_en.txt'
    script.write_text('\n\n'.join(row['text'] for row in records) + '\n', encoding='utf-8')
    paragraphs = []
    for row in records:
        digest = hashlib.sha256(row['text'].encode()).hexdigest()
        paragraphs.append(dict(
            id=row['id'], section=row['section'], start=row['start'], end=row['end'], tempo=tempo,
            source_sha256=digest, translated_text_sha256=digest, speech_seconds=row['speech_seconds'],
            added_pause=row['added_pause'],
        ))
    report = dict(
        status='passed', language='en', voice_id=profile['voice_id'], backend_language=profile['backend_language'],
        target_seconds=config['target_seconds'], frames_at_48000=cursor, fixed_tempo=tempo, pitch_shift_applied=False,
        paragraphs=paragraphs, filename=mp3.name, sha256=sha256_file(mp3), script_sha256=sha256_file(script),
        independent_native_listening_review=False, caption_method='provider word metadata',
        source_backend_commit=profiles['source_commit'],
    )
    (delivery / 'REPORTS' / 'en.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    for path in prepared:
        path.unlink()
    print('EN_MASTER_EXACT', config['target_seconds'], cursor, 'fixed_tempo', tempo, flush=True)


if __name__ == '__main__':
    main()
