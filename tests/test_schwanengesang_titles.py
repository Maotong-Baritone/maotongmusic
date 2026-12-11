from __future__ import annotations
import copy
import json
import shutil
import subprocess
import unittest

from test_composer_navigation import ROOT, PRELUDE
from tools.update_bilingual_titles import plan_updates

FOLDER = ROOT / 'output/bilingual_title_trial/2026-11-03/round-3'


class SchwanengesangTitlesTest(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads((FOLDER / 'manifest.json').read_text(encoding='utf-8'))
        self.before = json.loads((ROOT / 'data.json').read_text(encoding='utf-8'))
        by_id = {row['public_id']: row for row in self.before}
        for proposal in self.manifest['proposals']:
            for member in proposal['members']:
                row = by_id[member['public_id']]
                row['title'], row['work'] = member['source_title'], member['source_work']
                row.pop('bilingual_title', None)
        for correction in self.manifest['work_corrections']:
            row = by_id[correction['public_id']]
            row.update(title=correction['title'], work=correction['source_work'])
            row.pop('bilingual_title', None)

    def test_catalog_identity_collection_order_and_prior_titles(self):
        after, changes = plan_updates(self.before, self.manifest)
        self.assertEqual(len(changes), 24)
        self.assertEqual(len(after), len(self.before))
        self.assertFalse(plan_updates(after, self.manifest)[1])
        before_by_id = {row['public_id']: row for row in self.before}
        after_by_id = {row['public_id']: row for row in after}
        for uid in ['7edc3890-3b85-54b8-9744-9c58b8285d31', '1f1ec805-392b-5061-972e-ab87d340ab7c', 'de933f92-6574-5562-99f6-0c1bada4b935']:
            self.assertEqual(after_by_id[uid], before_by_id[uid])
        taubenpost = after_by_id['220bbb79-75ef-549b-9ec5-a781c3ec53b9']
        self.assertEqual(taubenpost['bilingual_title']['catalog_number'], 'D. 965A')
        self.assertIn('第14首', taubenpost['title'])
        self.assertNotIn('No. 14', taubenpost['title'])
        stadt = after_by_id['40df6e32-13c9-5126-8cb3-98a1590ecd22']
        self.assertNotIn('[fr]', stadt['title'])
        self.assertIn('[fr]', stadt['bilingual_title']['source_title'])
        self.assertEqual(stadt['language'], '德语')
        numbers = {row['bilingual_title']['catalog_number'] for row in after if row.get('bilingual_title') and row['bilingual_title']['catalog_number'].startswith('D. 957 No.')}
        self.assertEqual(numbers, {f'D. 957 No. {i}' for i in range(1, 14)})
        am_meer = [row for row in after if row.get('bilingual_title', {}).get('catalog_number') == 'D. 957 No. 12']
        self.assertEqual(len(am_meer), 2)
        self.assertTrue(any('降A大调' in row['title'] for row in am_meer))
        for change in changes:
            for key in change['before'].keys() | change['after'].keys():
                if key not in {'title', 'work', 'bilingual_title'}:
                    self.assertEqual(change['before'].get(key), change['after'].get(key))

    def test_false_memberships_and_conflicting_language_are_not_silently_inherited(self):
        after, _ = plan_updates(self.before, self.manifest)
        by_id = {row['public_id']: row for row in after}
        for correction in self.manifest['work_corrections']:
            row = by_id[correction['public_id']]
            self.assertEqual(row['work'], '')
            self.assertEqual(row['title'], correction['title'])
        conflicting = copy.deepcopy(self.before)
        next(row for row in conflicting if row['public_id'] == '40df6e32-13c9-5126-8cb3-98a1590ecd22')['language'] = '法语'
        with self.assertRaisesRegex(ValueError, '语言已变化'):
            plan_updates(conflicting, self.manifest)

    @unittest.skipUnless(shutil.which('node'), 'Node.js is needed for catalog number checks')
    def test_d965a_search_does_not_match_d965(self):
        after, _ = plan_updates(self.before, self.manifest)
        song = next(row for row in after if row['public_id'] == '220bbb79-75ef-549b-9ec5-a781c3ec53b9')
        source = PRELUDE + '\nconst fixture=' + json.dumps(song, ensure_ascii=True) + r''';
assert(context.matchesSearch(fixture,'D965A'));
assert(context.matchesSearch(fixture,'信鸽'));
assert(context.matchesSearch(fixture,'传信鸽'));
assert(!context.matchesSearch(fixture,'D965'));
assert(!context.matchesSearch(fixture,'D957 No14'));
'''
        result = subprocess.run(['node', '-e', source], cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)


if __name__ == '__main__':
    unittest.main()
