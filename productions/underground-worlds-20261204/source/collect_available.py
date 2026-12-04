import argparse
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).parent
ARTIFACT_PREFIX = 'underground-worlds-draft-'


def is_complete_draft(payload, source_paragraphs):
    try:
        rows = json.loads(payload)
    except (UnicodeDecodeError, ValueError):
        return False
    return (
        isinstance(rows, list)
        and len(rows) == len(source_paragraphs)
        and all(
            isinstance(row, dict)
            and row.get('id') == source['id']
            and row.get('section') == source['section']
            and row.get('paragraph') == source['paragraph']
            and row.get('source_sha256') == source['source_sha256']
            and isinstance(row.get('text'), str)
            and row['text'].strip()
            for row, source in zip(rows, source_paragraphs)
        )
    )


def read_source_paragraphs(root):
    master = json.loads((root / 'MASTER_EN.json').read_text(encoding='utf-8'))
    source_paragraphs = [
        {
            'id': row['id'],
            'section': row['section'],
            'paragraph': row['paragraph'],
            'source_sha256': hashlib.sha256(row['text'].encode()).hexdigest(),
        }
        for row in master['paragraphs']
    ]
    assert len(source_paragraphs) == 40
    return source_paragraphs


def collect(artifacts, root):
    source_paragraphs = read_source_paragraphs(root)
    profiles = json.loads((root / 'VOICE_PROFILES_LOCKED.json').read_text(encoding='utf-8'))
    languages = {row['language'] for row in profiles['profiles']} - {'en'}

    out = root / 'MT_DRAFTS'
    saved = []
    for artifact in sorted(artifacts.glob(f'{ARTIFACT_PREFIX}*')):
        language = artifact.name.removeprefix(ARTIFACT_PREFIX)
        if not artifact.is_dir() or language not in languages:
            continue

        filename = f'{language}.json'
        candidates = list(artifact.rglob(filename))
        if len(candidates) != 1:
            print('SKIPPED_TRANSLATION_ARTIFACT', language, 'missing or ambiguous full draft', flush=True)
            continue
        payload = candidates[0].read_bytes()
        if not is_complete_draft(payload, source_paragraphs):
            print('SKIPPED_TRANSLATION_ARTIFACT', language, 'incomplete or stale draft', flush=True)
            continue

        out.mkdir(exist_ok=True)
        (out / filename).write_bytes(payload)
        saved.append(language)

    print('AVAILABLE_TRANSLATION_DRAFTS', ', '.join(saved) or 'none', flush=True)
    return saved


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('artifacts', type=Path)
    collect(parser.parse_args().artifacts, ROOT)
