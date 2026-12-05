import json
import re
from pathlib import Path


ROOT = Path(__file__).parent


def main():
    config = json.loads((ROOT / 'PROJECT_CONFIG.json').read_text())
    profiles = json.loads((ROOT / 'VOICE_PROFILES_LOCKED.json').read_text())
    english = next(profile for profile in profiles['profiles'] if profile['language'] == 'en')
    assert english['voice_id'] == 'en-US-AndrewNeural' and english['fixed_tempo'] == 0.98
    chapter_seconds = config['chapter_seconds']
    assert len(chapter_seconds) == 10 and sum(chapter_seconds) == config['target_seconds']

    draft = (ROOT / 'SCRIPT_EN_DRAFT.txt').read_text(encoding='utf-8')
    chapters = re.split(r'^# ', draft, flags=re.MULTILINE)
    assert len(chapters) == len(chapter_seconds) + 1 and not chapters[0].strip()
    sections = []
    rows = []
    for section_id, (chapter, duration) in enumerate(zip(chapters[1:], chapter_seconds), 1):
        heading, body = chapter.split('\n', 1)
        title = heading.split('|', 1)[1].strip()
        paragraphs = [text.strip() for text in body.split('\n\n') if text.strip()]
        assert title and len(paragraphs) == 4, section_id
        paragraph_ids = []
        for index, text in enumerate(paragraphs, 1):
            assert len(text) < 1200 and not re.search(r'\d', text), (section_id, index)
            row = dict(
                id=len(rows) + 1, section=section_id, paragraph=index, text=text,
                rehook=index in (1, 3), caveat_beat=index == 4,
                scene='Imagine' in text or 'Picture' in text,
            )
            rows.append(row)
            paragraph_ids.append(row['id'])
        sections.append(dict(id=section_id, title=title, target_seconds=duration, paragraph_ids=paragraph_ids))

    master = dict(
        target_seconds=config['target_seconds'], voice=english['voice_id'],
        fixed_tempo=english['fixed_tempo'], sections=sections, paragraphs=rows,
    )
    (ROOT / 'MASTER_EN.json').write_text(json.dumps(master, ensure_ascii=False, indent=2), encoding='utf-8')
    print('SCRIPT_PARAGRAPHS', len(rows), 'WORDS', sum(len(row['text'].split()) for row in rows))


if __name__ == '__main__':
    main()
