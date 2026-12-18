"""Batch tagging tool: export, review sheets and a validated import, on a fictional catalog."""
import contextlib
import csv
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import repertoire_batch as rb  # noqa: E402

U = '00000000-0000-4000-8000-0000000000d{}'.format
SET_DESC = '诗人：Max Muster / 马克斯·穆斯特 1. Erstes Lied 2. Zweites Lied'
ROWS = [
    {'public_id': U(1), 'title': 'Liederkreis, Op. 3/歌集', 'work': '', 'category': '声乐套曲', 'voice_types': '',
     'tonality': '', 'language': '德语', 'composer': 'Clara Beispiel/克拉拉', 'description': SET_DESC},
    {'public_id': U(2), 'title': 'Erstes Lied / 第一首, Op. 3 No. 1（高声部版）', 'work': 'Liederkreis, Op. 3',
     'category': '艺术歌曲', 'voice_types': '高声部、钢琴', 'tonality': '', 'language': '德语',
     'composer': 'Clara Beispiel/克拉拉', 'description': '穆斯特词，歌集第1首。',
     'bilingual_title': {'original_title': 'Erstes Lied', 'title_zh': '第一首', 'aliases_zh': ['头一首'],
                         'catalog_number': 'Op. 3 No. 1', 'translation_status': 'provisional'}},
    {'public_id': U(3), 'title': 'Erstes Lied / 第一首, Op. 3 No. 1（中声部版）', 'work': 'Liederkreis, Op. 3',
     'category': '艺术歌曲', 'voice_types': '中声部、钢琴', 'tonality': '', 'language': '德语',
     'composer': 'Clara Beispiel/克拉拉', 'description': '穆斯特词，歌集第1首。',
     'bilingual_title': {'original_title': 'Erstes Lied', 'title_zh': '第一首', 'aliases_zh': [],
                         'catalog_number': 'Op. 3 No. 1', 'translation_status': 'provisional'}},
    {'public_id': U(4), 'title': 'Zweites Lied / 第二首, Op. 3 No. 2（C大调）', 'work': 'Liederkreis, Op. 3',
     'category': '艺术歌曲', 'voice_types': '独唱、钢琴', 'tonality': 'C调', 'language': '德语',
     'composer': 'Clara Beispiel/克拉拉', 'description': '用户提供的乐谱PDF。'},
    {'public_id': U(5), 'title': 'Anderes Lied, Op. 30', 'work': '', 'category': '艺术歌曲', 'voice_types': '独唱、钢琴',
     'tonality': '', 'language': '德语', 'composer': 'Clara Beispiel/克拉拉', 'description': ''},
]
SUGGESTIONS = {
    'batch': {'secondary': ['风格甲']},
    'works': {'op3no1': {'core': ['花卉'], 'secondary': ['新愁'], 'reason': '花开了。'},
              'op3no2': {'core': ['爱情'], 'secondary': [], 'reason': '表白。'}},
    'new_tags': [
        {'id': 'tag-new-sorrow', 'name_zh': '新愁', 'name_en': 'New sorrow', 'category': 'emotion', 'aliases': [],
         'definition': '测试用标签。', 'recommend': False},
        {'id': 'tag-style-a', 'name_zh': '风格甲', 'name_en': 'Style A', 'category': 'musical-features', 'aliases': [],
         'definition': '测试用风格。', 'group_id': 'styles', 'reading_id': 'test-style-a', 'recommend': True},
    ],
}


def run(*argv):
    err = io.StringIO()
    with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(err):
        code = rb.main(list(argv))
    return code, out.getvalue() + err.getvalue()


def edit_csv(path, changes):
    with path.open(encoding='utf-8-sig') as fh:
        rows = list(csv.DictReader(fh))
    key = '编号' if '编号' in rows[0] else 'id'
    for row in rows:
        row.update(changes.get(row[key], {}))
    rb.write_csv(path, list(rows[0]), rows)


class BatchToolTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.data = self.tmp / 'data'
        shutil.copytree(ROOT / 'repertoire' / 'data', self.data)
        self.catalog = self.tmp / 'catalog.json'
        self.catalog.write_text(json.dumps(ROWS, ensure_ascii=False), encoding='utf-8')
        self.batch = self.tmp / 'batch-test'
        self.base = ['--data-dir', str(self.data), '--catalog', str(self.catalog)]

    def export(self):
        code, out = run(*self.base, 'export', '--batch', str(self.batch), '--composer', 'Clara Beispiel',
                        '--match', r'Op\. 3\b', '--period', 'romantic')
        self.assertEqual(code, 0, out)
        return json.loads((self.batch / 'batch.json').read_text(encoding='utf-8'))

    def sheets(self):
        self.export()
        (self.batch / 'suggestions.json').write_text(json.dumps(SUGGESTIONS, ensure_ascii=False), encoding='utf-8')
        code, out = run(*self.base, 'sheet', '--batch', str(self.batch))
        self.assertEqual(code, 0, out)

    def test_export_groups_cycle_songs_and_versions(self):
        batch = self.export()
        works = {w['key']: w for w in batch['works']}
        self.assertEqual(list(works), ['op3', 'op3no1', 'op3no2'])  # Op. 30 is a different opus
        self.assertEqual(batch['composer']['status'], 'new')
        self.assertEqual(works['op3']['scores'], [{'public_id': U(1), 'role': 'complete'}])
        song = works['op3no1']
        self.assertEqual((song['parent_key'], song['sequence'], song['title_zh_status']), ('op3', 1, 'provisional'))
        self.assertEqual([v['label'] for v in song['versions']], ['高声部版 · 独唱与钢琴', '中声部版 · 独唱与钢琴'])
        self.assertEqual(song['scores'], [{'public_id': U(1), 'role': 'contained'}])
        second = works['op3no2']
        self.assertEqual((second['title_original'], second['title_zh']), ('Zweites Lied', '第二首'))
        self.assertEqual(second['versions'][0]['label'], 'C 调 · 独唱与钢琴')
        # The cycle names the poet once; songs inherit it whether they say 「穆斯特词」 or nothing.
        self.assertEqual(second['text_authors'], [{'name': 'Max Muster', 'name_zh': '马克斯·穆斯特'}])
        ai_input = (self.batch / 'ai_input.md').read_text(encoding='utf-8')
        self.assertIn('| op3no2 | op3 | 2 | Zweites Lied | 第二首 | Max Muster |', ai_input)
        self.assertIn('花卉（自然）', ai_input)
        self.assertNotIn('\r\n', (self.batch / 'batch.json').read_bytes().decode('utf-8'))

    def test_set_genre_comes_from_its_collection_scores_not_the_first_row(self):
        rows = [{**ROWS[0], 'public_id': U(6), 'title': 'Liederkreis, Op. 3（整套）', 'category': '艺术歌曲'}] + ROWS
        self.catalog.write_text(json.dumps(rows, ensure_ascii=False), encoding='utf-8')
        works = {w['key']: w for w in self.export()['works']}
        self.assertEqual(works['op3']['genre'], 'song-cycle')
        self.assertEqual([s['public_id'] for s in works['op3']['scores']], [U(6), U(1)])

    def test_poet_given_by_reviewer_fills_the_batch_and_refuses_a_different_poet(self):
        args = [*self.base, 'export', '--batch', str(self.batch), '--composer', 'Clara Beispiel', '--match', r'Op\. 3\b']
        code, out = run(*args, '--poet', 'Max Muster / 马克斯·穆斯特')
        self.assertEqual(code, 0, out)
        batch = json.loads((self.batch / 'batch.json').read_text(encoding='utf-8'))
        poet = {'name': 'Max Muster', 'name_zh': '马克斯·穆斯特'}
        self.assertTrue(all(w['text_authors'] == [poet] for w in batch['works']))
        self.assertEqual(batch['selection']['poet'], 'Max Muster / 马克斯·穆斯特')
        code, out = run(*args, '--force', '--poet', 'Otto Anders / 奥托')
        self.assertNotEqual(code, 0)
        self.assertIn('与 --poet 不一致', out)
        # A song that names only a Chinese surname must match the poet too.
        code, out = run(*[*self.base, 'export', '--batch', str(self.batch), '--composer', 'Clara Beispiel',
                          '--match', r'Op\. 3 No\. 1\b'], '--force', '--poet', 'Otto Anders / 奥托·安德斯')
        self.assertNotEqual(code, 0)
        self.assertIn('op3no1', out)
        code, out = run(*args, '--force', '--poet', 'Max Muster')
        self.assertNotEqual(code, 0)
        self.assertIn('原名 / 中文名', out)

    def test_import_follows_review_and_keeps_formal_data(self):
        self.sheets()
        review = rb.read_csv(self.batch / 'review.csv')
        self.assertEqual(review[1]['建议次要标签'], '新愁、风格甲')  # batch style tag added once per tagged work
        self.assertEqual(review[0]['建议次要标签'], '')  # the cycle was left blank, so no shared tag either
        edit_csv(self.batch / 'review.csv', {'op3no1': {'确认': 'y'}, 'op3no2': {'改后核心标签': '思念、梦境'}})
        edit_csv(self.batch / 'new_tags.csv', {'tag-new-sorrow': {'确认': 'n'}, 'tag-style-a': {'确认': '是'}})
        before = {p.name: p.read_bytes() for p in self.data.iterdir()}
        out_dir = self.tmp / 'out'
        code, out = run(*self.base, 'import', '--batch', str(self.batch), '--out', str(out_dir))
        self.assertEqual(code, 0, out)
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.data.iterdir()})
        self.assertIn('新标签「新愁」未确认，已略去', out)
        self.assertIn('所属套曲尚未确认标签', out)
        self.assertIn('谱件关联 6 条，可用 6 条', out)
        works = {w['title_original']: w for w in json.loads((out_dir / 'works.json').read_text(encoding='utf-8'))['works']}
        self.assertEqual(works['Liederkreis']['tags'], [])
        self.assertEqual(works['Erstes Lied']['tags'], [{'tag_id': 'tag-flowers', 'weight': 'core'},
                                                         {'tag_id': 'tag-style-a', 'weight': 'secondary'}])
        self.assertEqual([t['tag_id'] for t in works['Zweites Lied']['tags']], ['tag-longing', 'tag-dream'])
        self.assertEqual(works['Erstes Lied']['parent_id'], works['Liederkreis']['id'])
        self.assertEqual(works['Erstes Lied']['review_status'], 'pending')
        text = (out_dir / 'works.json').read_text(encoding='utf-8')
        self.assertTrue(text.startswith((self.data / 'works.json').read_text(encoding='utf-8').rsplit('\n    }', 1)[0]))
        tags = json.loads((out_dir / 'tags.json').read_text(encoding='utf-8'))['tags']
        self.assertIn('tag-style-a', [t['id'] for t in tags])
        self.assertNotIn('tag-new-sorrow', [t['id'] for t in tags])

    def test_import_refuses_unknown_tags_and_repeat_runs(self):
        self.sheets()
        edit_csv(self.batch / 'review.csv', {'op3no1': {'改后核心标签': '不存在的标签'}})
        code, out = run(*self.base, 'import', '--batch', str(self.batch), '--out', str(self.tmp / 'out'))
        self.assertEqual(code, 1)
        self.assertIn('标签「不存在的标签」不在标签表中', out)
        self.assertFalse((self.tmp / 'out').exists())
        edit_csv(self.batch / 'review.csv', {'op3no1': {'改后核心标签': '', '确认': 'y'}})
        code, out = run(*self.base, 'import', '--batch', str(self.batch), '--write')
        self.assertEqual(code, 0, out)
        code, out = run(*self.base, 'import', '--batch', str(self.batch), '--write')
        self.assertEqual(code, 1)
        self.assertIn('已关联到其他作品', out)

    def test_import_refuses_a_score_of_another_song(self):
        self.sheets()
        path = self.batch / 'batch.json'
        batch = json.loads(path.read_text(encoding='utf-8'))
        batch['works'][2]['versions'][0]['scores'] = [{'public_id': U(5), 'role': 'standalone'}]  # Op. 30, not this song
        path.write_text(json.dumps(batch, ensure_ascii=False), encoding='utf-8')
        edit_csv(self.batch / 'review.csv', {'op3no2': {'确认': 'y'}})
        code, out = run(*self.base, 'import', '--batch', str(self.batch), '--out', str(self.tmp / 'out'))
        self.assertEqual(code, 1)
        self.assertIn(f'{U(5)} standalone → mismatch', out)
        self.assertFalse((self.tmp / 'out').exists())

    def test_sheet_rejects_tags_outside_the_vocabulary(self):
        self.export()
        bad = {'works': {'op3no1': {'core': ['编造的标签'], 'secondary': [], 'reason': ''}}}
        (self.batch / 'suggestions.json').write_text(json.dumps(bad, ensure_ascii=False), encoding='utf-8')
        code, out = run(*self.base, 'sheet', '--batch', str(self.batch))
        self.assertEqual(code, 1)
        self.assertIn('编造的标签', out)

    def test_preview_flag_cannot_write_formal_data(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            rb.main([*self.base, 'import', '--batch', str(self.batch), '--write', '--assume-yes'])


if __name__ == '__main__':
    unittest.main()
