"""Apply the user's original-singing-language convention to twelve reviewed excerpts."""
import copy
import hashlib
import json
import re
import shutil
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.publish_brahms_op116 import atomic_bytes, json_bytes, prepend_json
from tools.publish_local_musicals import denver_now
from submission_store import sync_catalog

BASE = ROOT / 'output/local_sheetmusic/2026-10-30/original_language_correction'
CORRECTION = 'original-singing-language-20261030'
LANGUAGES = {
    35: ('意大利语', '意大利语与英语对照的', '意大利语原词、附英语译词的'),
    37: ('意大利语', '意大利语及英语对照', '意大利语原词，附英语译词'),
    41: ('意大利语', '意大利语、英语对照', '意大利语原词，附英语译词'),
    43: ('意大利语', '中意歌词对照', '意大利语原词，附汉语译配'),
    46: ('意大利语', '意大利语与英语对照', '意大利语原词，附英语译词'),
    50: ('法语', '法语与英语对照', '法语原词，附英语译词'),
    51: ('法语', '原文及英语对照', '法语原词，附英语译词'),
    52: ('法语', '中法对照', '法语原词，附汉语译配'),
    53: ('法语', '法语与英语对照', '法语原词，附英语译词'),
    56: ('意大利语', '意大利语、英语对照', '意大利语原词，附英语译词'),
    57: ('意大利语', '意大利语与英语对照', '意大利语原词，附英语译词'),
    58: ('意大利语', '意大利语、英语对照', '意大利语原词，附英语译词'),
}


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def main():
    old_bytes = (ROOT / 'data.json').read_bytes()
    data = json.loads(old_bytes)
    aria = ROOT / 'output/local_sheetmusic/2026-10-30/aria_folder'
    drafts = {r['n']: r for n in range(1, 7) for r in read(aria / 'batches' / f'{n:02d}' / 'draft_catalog.json')['entries']}
    target_ids = {drafts[n]['public_id']: (n, *rule) for n, rule in LANGUAGES.items()}
    assert len(target_ids) == 12 and len(data) == 5230
    assert not any(r.get('correction_id') == CORRECTION for r in read(ROOT / 'logs.json')), 'Already applied'
    before = {r['public_id']: copy.deepcopy(r) for r in data if r['public_id'] in target_ids}
    assert len(before) == 12 and all(r['language'] == '多语种' for r in before.values())
    old_multi = [r for r in data if r.get('language') == '多语种']
    assert len(old_multi) == 35
    preserved_multi = [r for r in old_multi if r['public_id'] not in target_ids]
    assert len(preserved_multi) == 23 and all(r['category'] == '乐谱书/曲集' for r in preserved_multi)
    changes = []
    for row in data:
        if row['public_id'] not in target_ids:
            continue
        n, language, phrase, revised_phrase = target_ids[row['public_id']]
        assert row['description'].count(phrase) == 1
        row['language'] = language
        row['description'] = row['description'].replace(phrase, revised_phrase)
        changes.append(dict(n=n, public_id=row['public_id'], title=row['title'], before=before[row['public_id']], after=copy.deepcopy(row)))
    assert sum(r['language'] == '多语种' for r in data) == 23
    assert sum(c['after']['language'] == '意大利语' for c in changes) == 8
    assert sum(c['after']['language'] == '法语' for c in changes) == 4
    # Preserve unrelated JSON bytes and every field other than language/description.
    original_text = old_bytes.decode('utf-8')
    decoder = json.JSONDecoder()
    pos = original_text.index('[') + 1
    pieces, previous = [], 0
    for row in data:
        while original_text[pos].isspace() or original_text[pos] == ',':
            pos += 1
        old_row, end = decoder.raw_decode(original_text, pos)
        segment = original_text[pos:end]
        if row['public_id'] in target_ids:
            assert {k: v for k, v in old_row.items() if k not in ('language', 'description')} == {k: v for k, v in row.items() if k not in ('language', 'description')}
            assert segment.count('"language": "多语种"') == 1
            segment = segment.replace('"language": "多语种"', '"language": ' + json.dumps(row['language'], ensure_ascii=False), 1)
            old_description = json.dumps(old_row['description'], ensure_ascii=False)
            assert segment.count(old_description) == 1
            segment = segment.replace(old_description, json.dumps(row['description'], ensure_ascii=False), 1)
        else:
            assert old_row == row
        pieces.extend((original_text[previous:pos], segment))
        previous, pos = end, end
    pieces.append(original_text[previous:])
    new_bytes = ''.join(pieces).encode('utf-8')
    assert json.loads(new_bytes) == data
    BASE.mkdir(parents=True, exist_ok=False)
    backup = BASE / 'baseline'
    backup.mkdir()
    names = ['data.json', 'logs.json', 'literature.json', 'storage-manifest.json', 'site-config.json']
    for name in names:
        shutil.copyfile(ROOT / name, backup / name)
    with sqlite3.connect(ROOT / 'submissions.db') as db, sqlite3.connect(backup / 'submissions.db') as saved:
        db.backup(saved)
        old_submissions = db.execute('SELECT * FROM submissions ORDER BY id').fetchall()
    pdf_hashes = {c['public_id']: sha(ROOT / 'scores' / c['before']['filename']) for c in changes}
    log = dict(date=denver_now().strftime('%Y-%m-%d %H:%M'), type='update', correction_id=CORRECTION, updated_count=12, msg='更正12份歌剧选段的语言分类：8份为意大利语、4份为法语。按作品原文演唱语言著录，谱下译词不再计入多语种；原词与译词说明分别保留，实际包含不同原文语言作品的曲集仍保留多语种。')
    atomic_bytes(BASE / 'changes.json', json_bytes(dict(rule='作品原文演唱语言；附译词不计入语言分类', changes=changes, preserved_multilingual_collections=[dict(public_id=r['public_id'], title=r['title']) for r in preserved_multi], user_instruction='不要把下面配的翻译当成其某一语言，还是按照意大利语来标记')))
    old_logs = (ROOT / 'logs.json').read_bytes()
    atomic_bytes(ROOT / 'data.json', new_bytes)
    try:
        atomic_bytes(ROOT / 'logs.json', prepend_json(old_logs, [log]))
        sync_catalog(data, ROOT / 'submissions.db')
        with sqlite3.connect(ROOT / 'submissions.db') as db:
            assert old_submissions == db.execute('SELECT * FROM submissions ORDER BY id').fetchall()
            assert db.execute('SELECT COUNT(*) FROM catalog_items WHERE is_current=1').fetchone()[0] == 5230
        for name in names[2:]:
            assert (ROOT / name).read_bytes() == (backup / name).read_bytes()
        assert all(sha(ROOT / 'scores' / c['after']['filename']) == pdf_hashes[c['public_id']] for c in changes)
    except Exception:
        atomic_bytes(ROOT / 'data.json', old_bytes)
        atomic_bytes(ROOT / 'logs.json', old_logs)
        sync_catalog(json.loads(old_bytes), ROOT / 'submissions.db')
        raise
    # Keep the historical frozen drafts intact; add an erratum to the user's existing review page.
    review = aria / 'review.html'
    shutil.copyfile(review, backup / 'aria-review.html')
    text = review.read_text(encoding='utf-8')
    by_id = {c['public_id']: c for c in changes}
    modified = []
    def update_table(match):
        block = match.group(0)
        found = [key for key in by_id if key in block]
        if not found:
            return block
        assert len(found) == 1 and block.count('<td>多语种</td>') == 1
        change = by_id[found[0]]
        modified.append(found[0])
        block = block.replace('<td>多语种</td>', '<td>' + change['after']['language'] + '</td>')
        return block.replace(html_escape(change['before']['description']), html_escape(change['after']['description']))
    text = re.sub(r'<tr>.*?</tr>', update_table, text, flags=re.S)
    assert set(modified) == set(by_id)
    notice = '<p><strong>语言分类更正：</strong>按作品原文演唱语言著录，附译词不计入“多语种”；本清单12条已更新。<a href="../original_language_correction/changes.json">查看更正明细</a>。</p>'
    text = text.replace('<main>', '<main>' + notice, 1)
    review.write_text(text, encoding='utf-8')
    with (aria / 'CONTINUATION.md').open('a', encoding='utf-8') as f:
        f.write('\nLanguage metadata was subsequently corrected per user: 12 excerpts now use their original singing language (8 Italian / 4 French), translations excluded. Frozen publication receipts retain the original upload history. Current review.html includes an erratum; see ../original_language_correction/changes.json.\n')
    receipt = dict(correction_id=CORRECTION, updated_count=12, italian=8, french=4, score_count=5230, preserved_multilingual_collections=23, pdf_files_unchanged=True, storage_manifest_unchanged=True, literature_unchanged=True, original_submissions_unchanged=True, website_status='awaiting_deployment')
    atomic_bytes(BASE / 'publication.json', json_bytes(receipt))
    print(json.dumps(receipt, ensure_ascii=False), flush=True)


def html_escape(value):
    import html
    return html.escape(value, quote=True)


if __name__ == '__main__':
    main()
