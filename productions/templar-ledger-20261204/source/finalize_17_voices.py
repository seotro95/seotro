"""Verify all published masters against the production scripts before packaging."""

import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from build_english_audio import verify_mp3
from publish_country import upload, validate_voice_report
from render_country import SLUG


ROOT = Path(__file__).parent
TITLE = 'Hồ sơ Hiệp sĩ Dòng Đền'


def download(tag, name, destination):
    subprocess.run([
        'gh', 'release', 'download', tag, '--repo', 'seotro95/seotro',
        '--pattern', name, '--dir', str(destination), '--clobber',
    ], check=True)
    return destination / name


def save_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def make_archive(archive, members, root):
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED, compresslevel=3) as bundle:
        for path in members:
            bundle.write(path, path.relative_to(root))
    with zipfile.ZipFile(archive) as bundle:
        assert bundle.testzip() is None, archive


def main():
    config = json.loads((ROOT / 'PROJECT_CONFIG.json').read_text())
    profiles = json.loads((ROOT / 'VOICE_PROFILES_LOCKED.json').read_text())
    master = json.loads((ROOT / 'MASTER_EN.json').read_text())
    final = ROOT / 'final_delivery'
    final.mkdir(exist_ok=True)
    tag = config['release']
    base_name = config['base_name']
    seconds = config['target_seconds']
    frames = config['frames_48000']
    voice_count = config['voice_count_requested']
    prompt_count = config['prompt_count']
    prompt_files = config['prompt_txt_count']
    duration = f'{seconds // 60}:{seconds % 60:02}'
    suffix = f'{seconds // 60}m{seconds % 60:02}s'
    release_url = f'https://github.com/seotro95/seotro/releases/tag/{tag}'
    asset_url = f'https://github.com/seotro95/seotro/releases/download/{tag}/'
    assert len(profiles['profiles']) == voice_count == 17
    assert {item['language'] for item in profiles['profiles']} == set(SLUG)
    assert next(item for item in profiles['profiles'] if item['language'] == 'fi')['voice_id'] == config['finnish_voice']

    audio_files = []
    script_files = []
    qa_files = []
    reports = []
    links = [f'BỘ {voice_count} GIỌNG ĐỌC — {TITLE.upper()} — {duration}', f'Mỗi bản dài {seconds} giây.', '']
    for profile in profiles['profiles']:
        language = profile['language']
        filename = f'{base_name}_{SLUG[language]}.mp3'
        audio = download(tag, filename, final)
        qa = download(tag, f'QA_{language}.json', final)
        report = json.loads(qa.read_text(encoding='utf-8'))
        assert report['language'] == language
        script = download(tag, f'SCRIPT_{language}.txt', final)
        if language == 'en':
            rows = master['paragraphs']
            manifest = json.loads((ROOT / 'EN_MASTER_TRANSFER.json').read_text())
            assert report['sha256'] == manifest['sha256'] and manifest['filename'] == filename
            published_document = download(tag, f'KICH_BAN_EN_{suffix}.txt', final)
            assert published_document.read_bytes() == script.read_bytes()
        else:
            rows = json.loads((ROOT / 'reviewed-translations' / f'{language}.json').read_text())

        validate_voice_report(config, profiles, master, rows, report, script, audio)
        verify_mp3(audio, frames, final / f'decode_{language}.wav')
        reports.append(dict(
            language=language, country=profile['country'], voice_id=profile['voice_id'], filename=filename,
            sha256=report['sha256'], script_sha256=report['script_sha256'],
            seconds=seconds, frames_48000=frames, fixed_tempo=report['fixed_tempo'],
            pitch_shift=False, source_backend_commit=profiles['source_commit'],
            independent_native_listening_review=False,
        ))
        audio_files.append(audio)
        script_files.append(script)
        qa_files.append(qa)
        links.extend([f'{profile["country"]} — {profile["name"]}', asset_url + filename, ''])
        print('FINAL_FULL_DECODE_PASSED', language, flush=True)

    assert len({report['sha256'] for report in reports}) == voice_count, 'Duplicate audio masters across languages'
    completed = [report['language'] for report in reports]
    state = dict(
        stage='all_17_voices_complete', project=config['project'], target_seconds=seconds,
        voices_completed=completed, voices_requested=voice_count, voice_profile_id=profiles['profile_id'],
        all_17_fully_decoded=True, all_17_sample_frames_48000=frames,
        independent_native_listening_review=False, actual_video_generated=False, video_edited=False,
    )
    save_json(final / 'RELEASE_STATE.json', state)
    save_json(final / 'QA_17_VOICES.json', reports)
    (final / 'LINK_TAI_17_VOICE.txt').write_text('\n'.join(links), encoding='utf-8')
    for name in ('VOICE_PROFILES_LOCKED.json', 'VOICE_PROFILES_CURRENT.json'):
        shutil.copyfile(ROOT / name, final / name)
    (final / 'DOC_TRUOC_KHI_DUNG.txt').write_text(
        f'{TITLE} có {voice_count} giọng đọc riêng, mỗi bản dài {duration}.\n'
        'Bản tiếng Anh dùng Andrew, bản tiếng Việt dùng Nam Minh và bản tiếng Phần Lan dùng Harri Neural. '
        'Các bản Anh, Tây Ban Nha, Pháp, Bồ Đào Nha và Phần Lan giữ tốc độ 0,98×. '
        'Mười hai bản còn lại căn theo từng đoạn tiếng Anh. Tất cả giữ nguyên cao độ.\n'
        f'Mỗi bản MP3 đã được giải mã trọn vẹn và xác minh đủ {frames:,} mẫu đơn kênh ở 48 kHz. '
        'Báo cáo QA ghi mã giọng, SHA-256 của MP3, SHA-256 của kịch bản và kết quả đối chiếu từng đoạn.\n'
        'Chưa kiểm nghe độc lập toàn bộ bản đọc bởi người bản ngữ từng nước. Backend gốc Melo chạy trên Linux; không chạy giao diện Windows. Bộ này chưa bao gồm MP4 dựng cuối.\n'
        f'Bộ tài liệu gồm kịch bản, phụ đề, danh mục nguồn, hướng dẫn dựng và {prompt_count} prompt cảnh im lặng '
        f'chia thành {prompt_files} tệp TXT.\n', encoding='utf-8',
    )
    (final / 'CONTINUE_HERE.txt').write_text(
        f'{TITLE} — {voice_count} verified voices, each {duration} and {frames} mono frames at 48 kHz.\n'
        'Published MP3 and script hashes were checked against each current narration paragraph. '
        'English Andrew, Vietnamese Nam Minh and Finnish Harri Neural use the locked voice IDs. '
        'The five starred voices use 0.98× tempo and original pitch.\n'
        f'The production documents contain {prompt_count} silent ten-second scene prompts in {prompt_files} TXT files, '
        f'with the closing shot using {seconds % 10 or 10} seconds of the final source clip.\n'
        f'Release {release_url}\n'
        f'Pinned voice backend {profiles["source_commit"]}\n', encoding='utf-8',
    )

    common = [final / name for name in ('VOICE_PROFILES_LOCKED.json', 'DOC_TRUOC_KHI_DUNG.txt', 'QA_17_VOICES.json')]
    voice_archive = final / f'{base_name}_17_VOICE_{suffix}.zip'
    make_archive(voice_archive, audio_files + [final / 'LINK_TAI_17_VOICE.txt'] + common, final)
    script_archive = final / f'{base_name}_17_KICH_BAN_VA_QA.zip'
    make_archive(script_archive, script_files + qa_files + [final / 'RELEASE_STATE.json'] + common, final)

    subprocess.run([sys.executable, str(ROOT / 'build_documents.py')], check=True)
    documents = ROOT / 'delivery'
    document_qa = json.loads((documents / 'DOCUMENT_QA.json').read_text())
    assert document_qa['target_seconds'] == seconds
    assert document_qa['prompt_count'] == prompt_count and document_qa['txt_files'] == prompt_files
    assert document_qa['prompt_file_counts'][-1] == (prompt_count - 1) % 10 + 1
    assert document_qa['last_source_used_seconds'] == (seconds % 10 or 10)
    document_qa.update(voices_completed=completed, all_17_fully_decoded=True)
    save_json(documents / 'DOCUMENT_QA.json', document_qa)
    release_files = [
        final / name for name in ('RELEASE_STATE.json', 'QA_17_VOICES.json', 'LINK_TAI_17_VOICE.txt',
                                  'VOICE_PROFILES_LOCKED.json', 'VOICE_PROFILES_CURRENT.json',
                                  'DOC_TRUOC_KHI_DUNG.txt', 'CONTINUE_HERE.txt')
    ]
    for path in release_files:
        shutil.copyfile(path, documents / path.name)
    pack = documents / f'{base_name}_TAI_LIEU_{suffix}.zip'
    document_files = [
        path for path in sorted(documents.rglob('*'))
        if path.is_file() and path.suffix.lower() not in ('.zip', '.mp3', '.wav')
    ]
    make_archive(pack, document_files, documents)
    for path in [voice_archive, script_archive, pack, documents / 'DOCUMENT_QA.json', *release_files]:
        upload(tag, path)

    notes = final / 'RELEASE_NOTES.txt'
    notes.write_text(
        f'{TITLE} có {voice_count} bản giọng đọc riêng, mỗi bản {duration}. '
        'Toàn bộ MP3 đã được giải mã trọn, xác minh SHA-256 và đối chiếu từng đoạn với kịch bản đã công bố.\n\n'
        f'Bộ tài liệu gồm kịch bản Anh, phụ đề SRT, {prompt_count} prompt cảnh im lặng chia {prompt_files} tệp TXT, '
        'hồ sơ nguồn, năm tiêu đề và năm prompt ảnh đại diện.\n', encoding='utf-8',
    )
    subprocess.run([
        'gh', 'release', 'edit', tag, '--repo', 'seotro95/seotro',
        '--title', f'{TITLE} — {duration} — {voice_count} giọng đọc và bộ prompt', '--notes-file', str(notes),
    ], check=True)
    print('ALL_SEVENTEEN_VERIFIED_PUBLISHED', flush=True)


if __name__ == '__main__':
    main()
