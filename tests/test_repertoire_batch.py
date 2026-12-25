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
V = '00000000-0000-4000-8000-0000000000e{}'.format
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

    def test_keys_are_spaced_like_the_rest_of_the_site(self):
        key = lambda t: rb.parse_row({'public_id': None, 'title': 'X', 'tonality': t})['key']
        self.assertEqual([key(t) for t in ('C调', '降E调', '降E大调', 'd小调', 'F#小调')],
                         ['C 调', '降 E 调', '降 E 大调', 'd 小调', 'F# 小调'])
        self.assertIsNone(key('e小调转E大调'))  # a key change is printed as the catalogue writes it

    def test_set_genre_comes_from_its_collection_scores_not_the_first_row(self):
        rows = [{**ROWS[0], 'public_id': U(6), 'title': 'Liederkreis, Op. 3（整套）', 'category': '艺术歌曲'}] + ROWS
        self.catalog.write_text(json.dumps(rows, ensure_ascii=False), encoding='utf-8')
        works = {w['key']: w for w in self.export()['works']}
        self.assertEqual(works['op3']['genre'], 'song-cycle')
        self.assertEqual([s['public_id'] for s in works['op3']['scores']], [U(6), U(1)])

    def test_sets_without_single_scores_are_split_by_their_own_track_lists(self):
        sets = [
            {'public_id': U(7), 'title': 'Abendkreis/晚歌集', 'work': '', 'category': '声乐套曲', 'voice_types': '', 'tonality': '',
             'language': '英语', 'composer': 'Clara Beispiel/克拉拉', 'description': '诗人：M. A. Muster / M. A. 穆斯特\n1. Abendlied\n2. Nachtlied'},
            {'public_id': U(8), 'title': 'Abendkreis/晚歌集', 'work': '', 'category': '声乐套曲', 'voice_types': '', 'tonality': '降调',
             'language': '英语', 'composer': 'Clara Beispiel/克拉拉', 'description': '1. Abendlied\n2. Nachtlied\n3. Zugabe'},
            {'public_id': U(9), 'title': 'Morgenkreis', 'work': '', 'category': '声乐套曲', 'voice_types': '', 'tonality': '',
             'language': '英语', 'composer': 'Clara Beispiel/克拉拉', 'description': '诗人：Otto Anders / 奥托·安德斯\nFrühlied no.1\nTaglied no.2'},
            # A single without numbers names its set in 「work」; the set lists no songs, so no contained link is made.
            {'public_id': V(1), 'title': 'Einzellied（单曲）', 'work': 'Liederbuch', 'category': '艺术歌曲', 'voice_types': '独唱、钢琴',
             'tonality': '', 'language': '英语', 'composer': 'Clara Beispiel/克拉拉', 'description': ''},
            {'public_id': V(2), 'title': 'Liederbuch（歌曲集）', 'work': '', 'category': '声乐套曲', 'voice_types': '', 'tonality': '',
             'language': '英语', 'composer': 'Clara Beispiel/克拉拉', 'description': '按现存谱页收录。'},
        ]
        self.catalog.write_text(json.dumps(sets, ensure_ascii=False), encoding='utf-8')
        code, out = run(*self.base, 'export', '--batch', str(self.batch), '--composer', 'Clara Beispiel', '--match', 'kreis|lied')
        self.assertEqual(code, 0, out)
        works = {w['key']: w for w in json.loads((self.batch / 'batch.json').read_text(encoding='utf-8'))['works']}
        song = lambda key: (works[key]['parent_key'], works[key]['sequence'], [s['public_id'] for s in works[key]['scores']])
        self.assertEqual(song('abendlied'), ('abendkreis', 1, [U(7), U(8)]))
        self.assertEqual(song('zugabe'), ('abendkreis', 3, [U(8)]))   # only the edition that lists it
        self.assertEqual(song('fruhlied'), ('morgenkreis', 1, [U(9)]))
        # Each set passes its own poet to its songs.
        self.assertEqual(works['nachtlied']['text_authors'], [{'name': 'M. A. Muster', 'name_zh': 'M. A. 穆斯特'}])
        self.assertEqual(works['taglied']['text_authors'], [{'name': 'Otto Anders', 'name_zh': '奥托·安德斯'}])
        self.assertEqual(works['einzellied']['parent_key'], 'liederbuch')
        self.assertEqual(works['einzellied']['text_authors'], [])
        # The reviewer can name one set's poet; its songs follow, the other sets keep their own.
        code, out = run(*self.base, 'export', '--batch', str(self.batch), '--force', '--composer', 'Clara Beispiel',
                        '--match', 'kreis|lied', '--poet', 'Liederbuch = Ida Dichter / 伊达·迪希特',
                        '--period', '20th-early', '--period', 'Morgenkreis=20th-late')
        self.assertEqual(code, 0, out)
        named = {w['key']: w for w in json.loads((self.batch / 'batch.json').read_text(encoding='utf-8'))['works']}
        self.assertEqual(named['einzellied']['text_authors'], [{'name': 'Ida Dichter', 'name_zh': '伊达·迪希特'}])
        self.assertEqual(named['taglied']['text_authors'], works['taglied']['text_authors'])
        # A period given for one set reaches the set and the songs split from its track list; the rest keep the batch's.
        self.assertEqual({k: named[k]['period'] for k in ('morgenkreis', 'fruhlied', 'taglied', 'abendkreis', 'zugabe', 'einzellied')},
                         {'morgenkreis': '20th-late', 'fruhlied': '20th-late', 'taglied': '20th-late',
                          'abendkreis': '20th-early', 'zugabe': '20th-early', 'einzellied': '20th-early'})
        code, out = run(*self.base, 'export', '--batch', str(self.batch), '--force', '--composer', 'Clara Beispiel',
                        '--match', 'kreis|lied', '--period', 'Morgenkreis=1950s')
        self.assertNotEqual(code, 0)
        self.assertIn('不是已有的时期 id', out)
        for poet, message in (('Nirgendwo=Ida Dichter / 伊达', '不在本批'), ('Morgenkreis=Ida Dichter / 伊达', '与 --poet 不一致')):
            code, out = run(*self.base, 'export', '--batch', str(self.batch), '--force', '--composer', 'Clara Beispiel',
                            '--match', 'kreis|lied', '--poet', poet)
            self.assertNotEqual(code, 0)
            self.assertIn(message, out)
        code, out = run(*self.base, 'export', '--batch', str(self.batch), '--force', '--composer', 'Clara Beispiel',
                        '--match', 'kreis|lied', '--poet', 'Liederbuch = Ida Dichter / 伊达·迪希特')
        self.assertEqual(works['einzellied']['scores'], [])
        self.assertEqual((works['liederbuch']['title_zh'], works['einzellied']['title_zh']), ('歌曲集', '单曲'))
        (self.batch / 'suggestions.json').write_text(json.dumps({'batch': {}, 'works': {}, 'new_tags': []}), encoding='utf-8')
        self.assertEqual(run(*self.base, 'sheet', '--batch', str(self.batch))[0], 0)
        code, out = run(*self.base, 'import', '--batch', str(self.batch), '--assume-yes', '--out', str(self.tmp / 'out'))
        self.assertEqual(code, 0, out)
        self.assertIn('谱件关联 12 条，可用 12 条', out)

    def test_a_single_takes_its_place_in_its_sets_bilingual_track_list(self):
        rows = [
            {'public_id': U(7), 'title': 'Tiergeschichten, M. 50/动物故事', 'work': '', 'category': '声乐套曲', 'voice_types': '',
             'tonality': '', 'language': '法语', 'composer': 'Clara Beispiel/克拉拉',
             'description': '1. Le Paon / 孔雀\r\n2. Le Grillon / 蟋蟀\r\n\r\n诗人：Jules Muster / 朱尔·穆斯特\r\n'},
            # A legacy single written Chinese first, naming its set with the number spelt another way.
            {'public_id': V(1), 'title': '孔雀/Le Paon', 'work': 'Tiergeschichten, M.50/动物故事', 'category': '艺术歌曲',
             'voice_types': '', 'tonality': '', 'language': '法语', 'composer': 'Clara Beispiel/克拉拉', 'description': ''},
        ]
        self.catalog.write_text(json.dumps(rows, ensure_ascii=False), encoding='utf-8')
        args = [*self.base, 'export', '--batch', str(self.batch), '--composer', 'Clara Beispiel', '--match', 'Tiergeschichten|Paon']
        code, out = run(*args)
        self.assertEqual(code, 0, out)
        works = json.loads((self.batch / 'batch.json').read_text(encoding='utf-8'))['works']
        self.assertEqual([w['key'] for w in works], ['m50', 'lepaon', 'legrillon'])
        cycle, paon, grillon = works
        self.assertEqual((cycle['title_original'], cycle['title_zh'], cycle['catalog_number']), ('Tiergeschichten', '动物故事', 'M. 50'))
        self.assertEqual((paon['parent_key'], paon['sequence'], paon['title_original'], paon['title_zh']), ('m50', 1, 'Le Paon', '孔雀'))
        self.assertEqual(paon['scores'], [{'public_id': U(7), 'role': 'contained'}])
        self.assertEqual([s['public_id'] for v in paon['versions'] for s in v['scores']], [V(1)])
        self.assertEqual((grillon['sequence'], grillon['title_original'], grillon['title_zh'], grillon['title_zh_status']),
                         (2, 'Le Grillon', '蟋蟀', 'legacy'))
        self.assertEqual(paon['text_authors'], grillon['text_authors'])
        self.assertEqual(grillon['text_authors'], [{'name': 'Jules Muster', 'name_zh': '朱尔·穆斯特'}])
        (self.batch / 'suggestions.json').write_text(json.dumps({'batch': {}, 'works': {}, 'new_tags': []}), encoding='utf-8')
        self.assertEqual(run(*self.base, 'sheet', '--batch', str(self.batch))[0], 0)
        code, out = run(*self.base, 'import', '--batch', str(self.batch), '--assume-yes', '--out', str(self.tmp / 'out'))
        self.assertEqual(code, 0, out)
        self.assertIn('谱件关联 4 条，可用 4 条', out)
        # A single that names the set but is missing from the set's own list is not guessed into place.
        rows.append({**rows[1], 'public_id': V(2), 'title': '蝉/La Cigale'})
        self.catalog.write_text(json.dumps(rows, ensure_ascii=False), encoding='utf-8')
        code, out = run(*args[:-1], 'Tiergeschichten|Paon|Cigale', '--force')
        self.assertNotEqual(code, 0)
        self.assertIn('不在这套谱自带的曲目表里', out)

    def test_a_set_filed_under_two_numbers_holds_the_songs_of_both(self):
        song = {'category': '艺术歌曲', 'voice_types': '', 'tonality': '', 'language': '德语', 'composer': 'Clara Beispiel/克拉拉',
                'description': '', 'work': 'Probe / 测试集, Op. 5、Op. 6'}
        # The catalogue keeps a number like 「Op. 5、Op. 6」 whole only in the bilingual title.
        whole = {'work': '', 'bilingual_title': {'original_title': 'Probe', 'title_zh': '测试集', 'catalog_number': 'Op. 5、Op. 6',
                                                'translation_status': 'legacy'}}
        rows = [
            {**song, **whole, 'public_id': V(1), 'title': 'Probe / 测试集, Op. 5、Op. 6（整套）'},
            {**song, **whole, 'public_id': V(2), 'title': 'Probe / 测试集, Op. 5、Op. 6（整套，高音调）', 'category': '乐谱书/曲集'},
            {**song, 'public_id': V(3), 'title': 'Erstes Lied / 第一首, Op. 5 No. 1'},
            {**song, 'public_id': V(4), 'title': 'Zweites Lied / 第二首, Op. 5 No. 2'},
            # Published as the last song of the set, under a number of its own.
            {**song, 'public_id': V(6), 'title': 'Spätes Lied / 晚来的歌, Op. 6（《测试集》第3首）'},
        ]
        self.catalog.write_text(json.dumps(rows, ensure_ascii=False), encoding='utf-8')
        code, out = run(*self.base, 'export', '--batch', str(self.batch), '--composer', 'Clara Beispiel', '--match', r'Op\. [56]\b')
        self.assertEqual(code, 0, out)
        self.assertNotIn('不关联谱件', out)
        works = {w['key']: w for w in json.loads((self.batch / 'batch.json').read_text(encoding='utf-8'))['works']}
        self.assertEqual(sorted(works), ['op5no1', 'op5no2', 'op5op6', 'spateslied'])
        self.assertEqual(([s['public_id'] for s in works['op5op6']['scores']], works['op5op6']['genre']), ([V(1), V(2)], 'song-collection'))
        self.assertEqual([(works[k]['parent_key'], works[k]['sequence']) for k in ('op5no1', 'op5no2', 'spateslied')],
                         [('op5op6', 1), ('op5op6', 2), ('op5op6', 3)])
        self.assertEqual([s['role'] for s in works['spateslied']['scores']], ['contained', 'contained'])
        # The site's own check takes both complete scores as holding all three songs.
        (self.batch / 'suggestions.json').write_text(json.dumps({'batch': {}, 'works': {}, 'new_tags': []}), encoding='utf-8')
        self.assertEqual(run(*self.base, 'sheet', '--batch', str(self.batch))[0], 0)
        code, out = run(*self.base, 'import', '--batch', str(self.batch), '--assume-yes', '--out', str(self.tmp / 'out'))
        self.assertEqual(code, 0, out)
        self.assertIn('谱件关联 11 条，可用 11 条', out)

    def test_a_set_without_its_own_score_heads_songs_that_nest_in_it_by_number(self):
        song = {'work': 'Probezyklus / 测试套曲, Op. 9', 'category': '艺术歌曲', 'voice_types': '中声部、钢琴', 'tonality': '',
                'language': '德语', 'composer': 'Clara Beispiel/克拉拉'}
        rows = [
            {**song, 'public_id': V(3), 'title': 'Erstes Lied / 第一首, Op. 9 No. 1（中声部版）', 'description': '穆斯特词，测试套曲第1首。'},
            {**song, 'public_id': V(4), 'title': 'Zweites Lied / 第二首, Op. 9 No. 2（中声部版）', 'description': '穆斯特词，测试套曲第2首。'},
            # A choral arrangement of the whole cycle is another work's score, not the set's own.
            {**song, 'public_id': V(5), 'title': 'Probezyklus / 测试套曲, Op. 9（混声合唱改编）', 'work': '', 'category': '合唱作品',
             'description': ''},
            # One song alone is not enough to stand for its set.
            {**song, 'public_id': V(6), 'title': 'Drittes Lied, Op. 11 No. 1', 'work': 'Anderes Heft, Op. 11', 'description': ''},
        ]
        self.catalog.write_text(json.dumps(rows, ensure_ascii=False), encoding='utf-8')
        args = [*self.base, 'export', '--batch', str(self.batch), '--composer', 'Clara Beispiel', '--match', r'Op\. (9|11)\b']
        code, out = run(*args, '--genre', 'Probezyklus=song-cycle')
        self.assertEqual(code, 0, out)
        self.assertIn('不是独唱谱，没有收入', out)
        self.assertIn('不关联谱件', out)
        batch = json.loads((self.batch / 'batch.json').read_text(encoding='utf-8'))
        self.assertEqual([r['public_id'] for r in batch['skipped_not_solo']], [V(5)])
        works = {w['key']: w for w in batch['works']}
        self.assertEqual(sorted(works), ['op11no1', 'op9', 'op9no1', 'op9no2'])
        cycle = works['op9']
        self.assertEqual((cycle['title_original'], cycle['title_zh'], cycle['catalog_number'], cycle['genre'], cycle['languages']),
                         ('Probezyklus', '测试套曲', 'Op. 9', 'song-cycle', ['de']))
        self.assertEqual((cycle['scores'], cycle['versions']), ([], []))
        self.assertEqual(cycle['text_authors'], [{'name_zh': '穆斯特'}])  # every song names the same poet
        first = works['op9no1']
        self.assertEqual((first['parent_key'], first['sequence'], first['scores']), ('op9', 1, []))
        self.assertEqual([s['public_id'] for v in first['versions'] for s in v['scores']], [V(3)])
        self.assertEqual((works['op11no1']['parent_key'], works['op11no1']['collection_title']), (None, 'Anderes Heft, Op. 11'))
        (self.batch / 'suggestions.json').write_text(json.dumps({'batch': {}, 'works': {}, 'new_tags': []}), encoding='utf-8')
        self.assertEqual(run(*self.base, 'sheet', '--batch', str(self.batch))[0], 0)
        with (self.batch / 'review.csv').open(encoding='utf-8-sig') as fh:
            self.assertEqual({r['编号']: r['谱件'] for r in csv.DictReader(fh)}['op9'], '乐谱库暂无整套谱')
        code, out = run(*self.base, 'import', '--batch', str(self.batch), '--assume-yes', '--out', str(self.tmp / 'out'))
        self.assertEqual(code, 0, out)
        self.assertIn('谱件关联 3 条，可用 3 条', out)
        imported = json.loads((self.tmp / 'out' / 'works.json').read_text(encoding='utf-8'))['works']
        parent = next(w for w in imported if w['title_original'] == 'Probezyklus')
        self.assertEqual(parent['scores'], [])
        self.assertEqual(sorted(w['sequence'] for w in imported if w.get('parent_id') == parent['id']), [1, 2])
        # Without --genre such a set is only a collection; the reviewer never overrides what a set's own scores say.
        code, out = run(*args, '--force')
        self.assertEqual(code, 0, out)
        self.assertEqual(json.loads((self.batch / 'batch.json').read_text(encoding='utf-8'))['works'][0]['genre'], 'song-collection')
        self.catalog.write_text(json.dumps(ROWS, ensure_ascii=False), encoding='utf-8')
        code, out = run(*self.base, 'export', '--batch', str(self.batch), '--composer', 'Clara Beispiel', '--match', r'Op\. 3\b',
                        '--force', '--genre', 'Liederkreis=song-collection')
        self.assertNotEqual(code, 0)
        self.assertIn('与 --genre song-collection 不一致', out)

    def test_an_existing_song_is_hung_under_its_new_set_and_nothing_else_changes(self):
        first = self.tmp / 'batch-first'
        code, out = run(*self.base, 'export', '--batch', str(first), '--composer', 'Clara Beispiel', '--match', 'Erstes Lied')
        self.assertEqual(code, 0, out)
        (first / 'suggestions.json').write_text(json.dumps(
            {'batch': {}, 'works': {'op3no1': {'core': ['花卉'], 'secondary': [], 'reason': '花。'}}, 'new_tags': []},
            ensure_ascii=False), encoding='utf-8')
        self.assertEqual(run(*self.base, 'sheet', '--batch', str(first))[0], 0)
        edit_csv(first / 'review.csv', {'op3no1': {'确认': 'y'}})
        code, out = run(*self.base, 'import', '--batch', str(first), '--write')
        self.assertEqual(code, 0, out)
        before = (self.data / 'works.json').read_text(encoding='utf-8')
        song = json.loads(before)['works'][-1]
        self.assertIsNone(song['parent_id'])

        batch = self.export()
        self.assertEqual(batch['attach'], [{'id': song['id'], 'title_original': 'Erstes Lied', 'parent_key': 'op3'}])
        self.assertEqual([w['key'] for w in batch['works']], ['op3', 'op3no2'])
        rest = {**SUGGESTIONS, 'works': {'op3no2': SUGGESTIONS['works']['op3no2']}}
        (self.batch / 'suggestions.json').write_text(json.dumps(rest, ensure_ascii=False), encoding='utf-8')
        self.assertEqual(run(*self.base, 'sheet', '--batch', str(self.batch))[0], 0)
        edit_csv(self.batch / 'review.csv', {'op3': {'改后核心标签': '爱情'}, 'op3no2': {'确认': 'y'}})
        edit_csv(self.batch / 'new_tags.csv', {'tag-new-sorrow': {'确认': 'n'}, 'tag-style-a': {'确认': 'y'}})
        code, out = run(*self.base, 'import', '--batch', str(self.batch), '--write')
        self.assertEqual(code, 0, out)
        after = (self.data / 'works.json').read_text(encoding='utf-8')
        works = {w['id']: w for w in json.loads(after)['works']}
        # The formal data copied in has Schumann's own Liederkreis, so the fictional one is told by its number too.
        cycle = next(w for w in works.values() if w['title_original'] == 'Liederkreis' and w['catalog_number'] == 'Op. 3')
        self.assertIn(f"挂到 {cycle['id']} 之下", out)
        self.assertEqual(works[song['id']], {**song, 'parent_id': cycle['id']})
        self.assertEqual(song['collection_title'], 'Liederkreis, Op. 3')  # kept from the first batch
        # Only that one value changed in the existing text; the new records follow it.
        patched = rb.set_parent(before, song['id'], cycle['id'])
        self.assertEqual(sum(x != y for x, y in zip(before.splitlines(), patched.splitlines())), 1)
        self.assertTrue(after.startswith(patched.rsplit('\n    }', 1)[0]))

    def test_poet_given_by_reviewer_fills_the_batch_and_refuses_a_different_poet(self):
        args = [*self.base, 'export', '--batch', str(self.batch), '--composer', 'Clara Beispiel', '--match', r'Op\. 3\b']
        code, out = run(*args, '--poet', 'Max Muster / 马克斯·穆斯特')
        self.assertEqual(code, 0, out)
        batch = json.loads((self.batch / 'batch.json').read_text(encoding='utf-8'))
        poet = {'name': 'Max Muster', 'name_zh': '马克斯·穆斯特'}
        self.assertTrue(all(w['text_authors'] == [poet] for w in batch['works']))
        self.assertEqual(batch['selection']['poet'], ['Max Muster / 马克斯·穆斯特'])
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

    def test_poets_can_be_given_song_by_song(self):
        args = [*self.base, 'export', '--batch', str(self.batch), '--composer', 'Clara Beispiel', '--match', r'Op\. 3\b', '--force']
        code, out = run(*args, '--poet', 'Max Muster / 马克斯·穆斯特',
                        '--poet', 'Op. 3 No. 2=Max Muster / 马克斯·穆斯特（德文译词） + 佚名（丹麦民歌原词）')
        self.assertEqual(code, 0, out)
        works = {w['key']: w for w in json.loads((self.batch / 'batch.json').read_text(encoding='utf-8'))['works']}
        poet = {'name': 'Max Muster', 'name_zh': '马克斯·穆斯特'}
        self.assertEqual([works[k]['text_authors'] for k in ('op3', 'op3no1')], [[poet], [poet]])
        self.assertEqual(works['op3no2']['text_authors'], [
            {**poet, 'role': '德文译词'}, {'name_zh': '佚名', 'anonymous': True, 'role': '丹麦民歌原词'}])
        code, out = run(*args, '--poet', 'Op. 3 No. 9=Max Muster / 马克斯·穆斯特')
        self.assertNotEqual(code, 0)
        self.assertIn('不在本批', out)
        code, out = run(*args, '--poet', 'Op. 3 No. 1=Otto Anders / 奥托·安德斯')  # the catalogue names someone else
        self.assertNotEqual(code, 0)
        self.assertIn('op3no1', out)

    def test_settings_that_share_a_title_are_kept_apart_by_their_numbers(self):
        def row(n, catalog, note=''):
            return {**ROWS[1], 'bilingual_title': None, 'public_id': U(n), 'title': f'Nachtlied / 夜歌, {catalog}', 'work': '', 'description': note}
        rows = [row(6, 'D. 224', '歌词首句为 Der du。'), row(7, 'D. 768'), row(8, 'D. 768（低声部版）')]
        self.catalog.write_text(json.dumps(rows, ensure_ascii=False), encoding='utf-8')
        code, out = run(*self.base, 'export', '--batch', str(self.batch), '--composer', 'Clara Beispiel', '--match', 'Nachtlied')
        self.assertEqual(code, 0, out)
        works = {w['key']: w for w in json.loads((self.batch / 'batch.json').read_text(encoding='utf-8'))['works']}
        self.assertEqual({k: w['catalog_number'] for k, w in works.items()}, {'nachtliedd224': 'D. 224', 'nachtliedd768': 'D. 768'})
        self.assertEqual({k: sum(len(v['scores']) for v in w['versions']) for k, w in works.items()},
                         {'nachtliedd224': 1, 'nachtliedd768': 2})
        self.assertEqual(works['nachtliedd224']['text_authors'], [])  # 「歌词首句为」 is not a poet called 歌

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

    def test_a_batch_may_hold_several_composers_and_add_versions(self):
        rows = json.loads(self.catalog.read_text(encoding='utf-8'))
        rows += [{'public_id': U(8), 'title': '合写的歌', 'work': '', 'category': '艺术歌曲', 'voice_types': '独唱、钢琴',
                  'tonality': '', 'language': '汉语', 'composer': '某甲、某乙', 'description': ''},
                 {'public_id': U(9), 'title': 'Anderes Lied, Op. 30（低声部版）', 'work': '', 'category': '艺术歌曲',
                  'voice_types': '低声部、钢琴', 'tonality': '', 'language': '德语', 'composer': 'Clara Beispiel/克拉拉', 'description': ''}]
        self.catalog.write_text(json.dumps(rows, ensure_ascii=False), encoding='utf-8')
        song = {'parent_key': None, 'sequence': None, 'title_zh': None, 'title_zh_status': None, 'aliases': [], 'catalog_number': None,
                'genre': 'art-song', 'period': None, 'text_authors': [], 'scores': []}
        version = lambda n: {'label': '谱件', 'key': None, 'voices': [], 'scores': [{'public_id': U(n), 'role': 'standalone'}]}
        batch = {'batch_id': 'batch-test', 'composers': [
                     {'status': 'new', 'name': 'Clara Beispiel', 'name_zh': '克拉拉', 'route_key': 'clara-beispiel'},
                     {'status': 'new', 'name': '某甲、某乙', 'name_zh': None, 'route_key': rb.route_key('某甲、某乙')}],
                 'works': [{**song, 'key': 'anders', 'composer': 'clara-beispiel', 'title_original': 'Anderes Lied', 'languages': ['de'],
                            'versions': [version(5)]},
                           {**song, 'key': 'hexie', 'composer': rb.route_key('某甲、某乙'), 'title_original': '合写的歌', 'languages': ['zh'],
                            'versions': [version(8)]}]}
        self.batch.mkdir(exist_ok=True)
        path = self.batch / 'batch.json'
        write = lambda value: path.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')
        write(batch)
        tagged = {'works': {k: {'core': ['爱情'], 'secondary': [], 'reason': '表白。'} for k in ('anders', 'hexie')}}
        (self.batch / 'suggestions.json').write_text(json.dumps(tagged, ensure_ascii=False), encoding='utf-8')
        code, out = run(*self.base, 'sheet', '--batch', str(self.batch))
        self.assertEqual(code, 0, out)
        self.assertEqual([r['备注'] for r in rb.read_csv(self.batch / 'review.csv')], ['Clara Beispiel', '某甲、某乙'])
        first = self.tmp / 'first'
        code, out = run(*self.base, 'import', '--batch', str(self.batch), '--assume-yes', '--out', str(first))
        self.assertEqual(code, 0, out)  # the joint credit is one entry and its score is accepted
        works = json.loads((first / 'works.json').read_text(encoding='utf-8'))['works'][-2:]
        names = {c['id']: c['name'] for c in json.loads((first / 'composers.json').read_text(encoding='utf-8'))['composers']}
        self.assertEqual([names[w['composer_id']] for w in works], ['Clara Beispiel', '某甲、某乙'])

        write({'batch_id': 'batch-more', 'composer': batch['composers'][0], 'works': [],
               'add_versions': [{'work_id': works[0]['id'], 'versions': [{**version(9), 'label': '低声部版', 'voices': ['low']}]}]})
        data = rb.load_data(first)
        after, notes = rb.plan_import(self.batch, data, True)  # a batch may only add scores to works already there
        self.assertEqual(after['works'], data['works'])
        self.assertEqual(after['versions']['versions'][-1]['id'], works[0]['id'] + '-v2')
        self.assertIn('不新增作品', notes[0])
        code, out = run('--data-dir', str(first), '--catalog', str(self.catalog), 'import', '--batch', str(self.batch))
        self.assertEqual(code, 0, out)  # the scores it adds are checked too
        self.assertIn('谱件关联 2 条，可用 2 条', out)
        write({'batch_id': 'batch-more', 'composer': batch['composers'][0], 'works': [], 'add_versions': []})
        with self.assertRaises(rb.BatchError):  # nothing at all is still refused
            rb.plan_import(self.batch, data, True)
        write({**batch, 'batch_id': 'batch-more', 'works': [{**batch['works'][0], 'key': 'anders', 'title_original': 'Neu', 'versions': []}],
               'add_versions': [{'work_id': works[0]['id'], 'versions': [{**version(9), 'label': '低声部版', 'voices': ['low']}]}]})
        after, notes = rb.plan_import(self.batch, data, True)
        self.assertEqual(after['works']['works'][:len(data['works']['works'])], data['works']['works'])
        self.assertEqual(after['versions']['versions'][-1]['id'], works[0]['id'] + '-v2')
        self.assertTrue(any('补 1 个谱件版本' in n for n in notes))

    def test_an_existing_song_can_be_hung_under_a_set_the_repertoire_already_has(self):
        self.sheets()
        path = self.batch / 'batch.json'
        batch = json.loads(path.read_text(encoding='utf-8'))
        data, _ = rb.plan_import(self.batch, rb.load_data(self.data), True)
        added = [w for w in data['works']['works'] if w.get('batch_id') == batch['batch_id']]
        home, song = added[0], added[1]
        self.assertEqual(song['parent_id'], home['id'])
        song['parent_id'] = None
        for name in ('review.csv', 'new_tags.csv'):
            rb.write_csv(self.batch / name, list(rb.read_csv(self.batch / name)[0]), [])
        public_id = U(9)
        write = lambda parent: path.write_text(json.dumps(
            {'batch_id': 'batch-later', 'composer': batch['composer'], 'works': [],
             'add_versions': [{'work_id': song['id'], 'versions': [
                 {'label': '谱件', 'key': None, 'voices': [], 'scores': [{'public_id': public_id, 'role': 'standalone'}]}]}],
             'attach': [{'id': song['id'], 'title_original': song['title_original'], 'parent_id': parent}]}, ensure_ascii=False), encoding='utf-8')
        write(home['id'])
        after, notes = rb.plan_import(self.batch, data, True)
        self.assertEqual(after['works']['works'], [{**w, 'parent_id': home['id']} if w['id'] == song['id'] else w for w in data['works']['works']])
        self.assertTrue(any(f"挂到 {home['id']} 之下" in n for n in notes))
        other = next(w for w in data['works']['works'] if w['genre'] in rb.SET_GENRES and w['composer_id'] != home['composer_id'])
        for wrong in ('rep-9999', added[2]['id'], other['id']):  # not there, only a song, someone else's set
            write(wrong)
            with self.assertRaises(rb.BatchError):
                rb.plan_import(self.batch, data, True)

    def test_a_new_song_can_join_a_set_the_repertoire_already_has(self):
        self.sheets()
        path = self.batch / 'batch.json'
        batch = json.loads(path.read_text(encoding='utf-8'))
        data, _ = rb.plan_import(self.batch, rb.load_data(self.data), True)
        home = next(w for w in data['works']['works'] if w.get('batch_id') == batch['batch_id'])
        song = {**batch['works'][0], 'key': 'spaet', 'title_original': 'Spätes Lied', 'parent_key': None, 'parent_id': home['id'],
                'sequence': 9, 'scores': [], 'versions': []}
        person = {'status': 'existing', 'id': home['composer_id'], 'name': batch['composer']['name'], 'route_key': batch['composer']['route_key']}
        write = lambda **change: path.write_text(json.dumps(
            {'batch_id': 'batch-later', 'composer': {**person, **change.pop('person', {})}, 'works': [{**song, **change}]}, ensure_ascii=False), encoding='utf-8')
        review = rb.read_csv(self.batch / 'review.csv')
        rb.write_csv(self.batch / 'review.csv', list(review[0]), [{**review[0], '编号': 'spaet'}])
        new_tags = self.batch / 'new_tags.csv'
        rb.write_csv(new_tags, list(rb.read_csv(new_tags)[0]), [])
        write()
        after, _ = rb.plan_import(self.batch, data, True)
        self.assertEqual((after['works']['works'][-1]['parent_id'], after['works']['works'][-1]['sequence']), (home['id'], 9))
        self.assertEqual(after['works']['works'][:-1], data['works']['works'])
        for wrong in ({'parent_id': 'rep-9999'}, {'person': {'id': 'composer-9999'}}):
            write(**wrong)
            with self.assertRaises(rb.BatchError):
                rb.plan_import(self.batch, data, True)

    def test_a_work_must_name_one_of_the_batch_composers(self):
        self.sheets()
        path = self.batch / 'batch.json'
        batch = json.loads(path.read_text(encoding='utf-8'))
        batch['composers'] = [batch.pop('composer')]
        path.write_text(json.dumps(batch, ensure_ascii=False), encoding='utf-8')
        code, out = run(*self.base, 'import', '--batch', str(self.batch), '--assume-yes')
        self.assertEqual(code, 1)
        self.assertIn('不在本批的 composers 里', out)

    def test_preview_flag_cannot_write_formal_data(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            rb.main([*self.base, 'import', '--batch', str(self.batch), '--write', '--assume-yes'])


if __name__ == '__main__':
    unittest.main()
