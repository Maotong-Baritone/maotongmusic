from __future__ import annotations

import copy
from contextlib import closing
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from test_composer_navigation import PRELUDE, ROOT
from tools import update_bilingual_titles as updater
from submission_store import init_database, sync_catalog


MANIFEST = ROOT / 'output/bilingual_title_trial/2026-11-03/batch-thirty.json'


class BilingualUpdateTest(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
        self.catalog = json.loads((ROOT / 'data.json').read_text(encoding='utf-8'))

    def original_catalog(self):
        catalog = copy.deepcopy(self.catalog)
        by_id = {row['public_id']: row for row in catalog}
        for proposal in self.manifest['proposals']:
            for member in proposal['members']:
                row = by_id[member['public_id']]
                row['title'], row['work'] = member['source_title'], member['source_work']
                row.pop('bilingual_title', None)
        return catalog

    def test_bounded_update_preserves_language_files_identifiers_and_other_records(self):
        before = self.original_catalog()
        after, changes = updater.plan_updates(before, self.manifest)
        self.assertEqual(len(changes), 37)
        self.assertEqual([r['public_id'] for r in before], [r['public_id'] for r in after])
        changed_ids = {r['public_id'] for r in changes}
        for old, new in zip(before, after):
            if old['public_id'] not in changed_ids:
                self.assertEqual(old, new)
            else:
                for key in old.keys() | new.keys():
                    if key not in {'title', 'work', 'bilingual_title'}:
                        self.assertEqual(old.get(key), new.get(key))
                self.assertEqual(new['bilingual_title']['source_title'], old['title'])
        self.assertEqual(before, self.original_catalog())
        self.assertFalse(updater.plan_updates(after, self.manifest)[1])

    def test_rejects_concurrent_title_identity_and_language_changes(self):
        uid = self.manifest['proposals'][0]['members'][0]['public_id']
        for key in ('title', 'filename', 'composer', 'language', 'work'):
            with self.subTest(key=key):
                catalog = self.original_catalog()
                next(row for row in catalog if row['public_id'] == uid)[key] = 'changed'
                with self.assertRaises(ValueError):
                    updater.plan_updates(catalog, self.manifest)

    def test_review_only_list_cannot_rewrite_batch_provenance(self):
        manifest = dict(self.manifest, scope='local_review_only')
        with self.assertRaisesRegex(ValueError, '仅供对照'):
            updater.plan_updates(self.catalog, manifest)

    def test_reviewed_voice_correction_checks_prior_value_and_can_be_reapplied(self):
        catalog = self.original_catalog()
        member = self.manifest['proposals'][0]['members'][0]
        uid = member['public_id']
        row = next(row for row in catalog if row['public_id'] == uid)
        row['voice_types'] = '男中音'
        member.update(voice_types='男中音', proposed_voice_types='女高音', voice_note='核对谱面角色')
        after, changes = updater.plan_updates(catalog, self.manifest)
        corrected = next(change['after'] for change in changes if change['public_id'] == uid)
        self.assertEqual(corrected['voice_types'], '女高音')
        self.assertEqual(corrected['bilingual_title']['source_voice_types'], '男中音')
        self.assertFalse(updater.plan_updates(after, self.manifest)[1])
        row['voice_types'] = '男高音'
        with self.assertRaisesRegex(ValueError, '声部已被另行修改'):
            updater.plan_updates(catalog, self.manifest)

    def test_apply_backup_mirror_and_repeat_are_consistent(self):
        self.check_application(rollback=False)

    def test_score_details_require_frozen_prior_value_and_evidence(self):
        for field, label, source, target in (('tonality', '调性', 'C调', 'a小调'),
                                              ('voice_count', '演唱人数', '独唱', '独唱、二重唱')):
            with self.subTest(field=field):
                manifest = copy.deepcopy(self.manifest)
                member = manifest['proposals'][0]['members'][0]
                member[f'proposed_{field}'] = target
                catalog = self.original_catalog()
                row = next(row for row in catalog if row['public_id'] == member['public_id'])
                row[field] = source
                with self.assertRaisesRegex(ValueError, f'{label}更正缺少'):
                    updater.plan_updates(catalog, manifest)
                member.update({f'source_{field}': source, f'{field}_note': '核对当前谱面的调号、主和弦或声部标记'})
                after, changes = updater.plan_updates(catalog, manifest)
                corrected = next(c['after'] for c in changes if c['public_id'] == row['public_id'])
                self.assertEqual(corrected[field], target)
                self.assertEqual(corrected['bilingual_title'][f'source_{field}'], source)
                self.assertEqual(corrected['filename'], row['filename'])
                self.assertEqual(corrected['language'], row['language'])
                self.assertFalse(updater.plan_updates(after, manifest)[1])
                row[field] = 'concurrent edit'
                with self.assertRaisesRegex(ValueError, f'{label}已被另行修改'):
                    updater.plan_updates(catalog, manifest)

    def test_unreviewed_score_details_remain_untouched(self):
        catalog = self.original_catalog()
        after, _ = updater.plan_updates(catalog, self.manifest)
        for old, new in zip(catalog, after):
            for field in ('tonality', 'voice_count'):
                self.assertEqual(old.get(field), new.get(field))

    def test_category_correction_requires_evidence_and_preserves_file_identity(self):
        catalog = self.original_catalog()
        proposal = self.manifest['proposals'][0]
        member = proposal['members'][0]
        row = next(row for row in catalog if row['public_id'] == member['public_id'])
        row['category'] = '艺术歌曲'
        proposal['category'] = '声乐套曲'
        member['source_category'] = '艺术歌曲'
        with self.assertRaisesRegex(ValueError, '分类更正缺少审核依据'):
            updater.plan_updates(catalog, self.manifest)

        member['category_note'] = '核对整套曲目与页码'
        after, changes = updater.plan_updates(catalog, self.manifest)
        new_row = next(change['after'] for change in changes if change['public_id'] == member['public_id'])
        self.assertEqual(new_row['category'], '声乐套曲')
        self.assertEqual(new_row['filename'], row['filename'])
        self.assertEqual(new_row['bilingual_title']['source_category'], '艺术歌曲')
        self.assertFalse(updater.plan_updates(after, self.manifest)[1])

        row['category'] = '其他声乐作品'
        with self.assertRaisesRegex(ValueError, '分类已被另行修改'):
            updater.plan_updates(catalog, self.manifest)

    def test_failed_database_sync_restores_catalog_and_logs(self):
        self.check_application(rollback=True)

    def check_application(self, rollback):
        manifest = copy.deepcopy(self.manifest)
        manifest['proposals'] = manifest['proposals'][:1]
        manifest['work_count'], manifest['record_count'] = 1, 1
        rows = self.original_catalog()[:]
        uid = manifest['proposals'][0]['members'][0]['public_id']
        rows = [row for row in rows if row['public_id'] == uid]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'data.json').write_bytes(updater.encoded(rows))
            (root / 'logs.json').write_bytes(updater.encoded([{'msg': 'existing log'}]))
            database = root / 'submissions.db'
            init_database(database)
            sync_catalog(rows, database)
            initial_data = (root / 'data.json').read_bytes()
            initial_logs = (root / 'logs.json').read_bytes()
            if rollback:
                count = 0

                def fail_once(items, db):
                    nonlocal count
                    count += 1
                    if count == 1:
                        raise RuntimeError('simulated failure')
                    sync_catalog(items, db)

                with patch.object(updater, 'sync_catalog', side_effect=fail_once):
                    with self.assertRaisesRegex(RuntimeError, 'simulated failure'):
                        updater.apply_local(root, manifest)
                self.assertEqual((root / 'data.json').read_bytes(), initial_data)
                self.assertEqual((root / 'logs.json').read_bytes(), initial_logs)
                expected_title = rows[0]['title']
            else:
                receipt = updater.apply_local(root, manifest)
                self.assertEqual(receipt['status'], 'applied_locally')
                self.assertFalse(receipt['remote_writes'])
                backup = Path(receipt['backup'])
                self.assertEqual((backup / 'data.before.json').read_bytes(), initial_data)
                self.assertTrue((backup / 'submissions.before.db').is_file())
                final_logs = (root / 'logs.json').read_bytes()
                self.assertEqual(updater.apply_local(root, manifest)['status'], 'already_applied')
                self.assertEqual((root / 'logs.json').read_bytes(), final_logs)
                expected_title = manifest['proposals'][0]['members'][0]['proposed_title']
            with closing(sqlite3.connect(database)) as connection:
                title = connection.execute('SELECT title FROM catalog_items WHERE public_id=?', (uid,)).fetchone()[0]
            self.assertEqual(title, expected_title)


@unittest.skipUnless(shutil.which('node'), 'Node.js is needed for title search checks')
class BilingualFrontendTest(unittest.TestCase):
    def run_js(self, source):
        result = subprocess.run(['node', '-e', PRELUDE + source], cwd=ROOT,
                                capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)

    def test_new_title_and_old_aliases_share_record_without_polluting_catalog_numbers(self):
        self.run_js(r"""
const song={title:'Gretchen am Spinnrade / 纺车旁的格丽卿, D. 118',
 bilingual_title:{source_title:'Gretchen am Spinnrade - D118',aliases_zh:['纺车旁的格蕾琴','纺车旁的格雷琴']}};
for(const q of ['格丽卿','格蕾琴','格雷琴','Gretchen D118','纺车旁的格雷琴 D118']) assert(context.matchesSearch(song,q),q);
assert(!context.matchesSearch(song,'D1180'));
const other={title:'Song D. 1',bilingual_title:{source_title:'Wrong old label D. 118',aliases_zh:['D118']}};
assert(!context.matchesSearch(other,'D118'));
""")

    def test_provisional_display_and_source_links_are_safe(self):
        self.run_js(r"""
const item={bilingual_title:{translation_status:'provisional',source_title:'<img src=x onerror=alert(1)>',
 aliases_zh:['<script>'],aliases_original:['<svg onload=alert(1)>'],translation_sources:[{url:'javascript:alert(1)',label:'bad'},
 {url:'https://example.test/song?a=1&b=2',label:'<b>Source</b>',access_note:'<img>'}]}};
assert(context.renderTranslationBadge(item).includes('暂译'));
assert.equal(context.renderTranslationBadge({}), '');
const html=context.renderTitleMetadata(item);
assert(html.includes('原文语义参考'));
assert(html.includes('&lt;img'));
assert(html.includes('&lt;b&gt;Source&lt;/b&gt;'));
assert(!html.includes('javascript:'));
assert(!html.includes('<script>'));
assert(!html.includes('<img'));
assert(!html.includes('<svg'));
assert(html.includes('rel="noopener noreferrer"'));
assert.equal(context.renderTitleMetadata({}), '');
""")

    def test_shared_original_alias_matches_both_versions_with_catalog_boundaries(self):
        self.run_js(r"""
const scores=['Litanei - D343','[Litanei] Am Tage Aller Seelen - D343'].map((source_title,id)=>({
 id,title:'Litanei / 万灵节, D. 343',bilingual_title:{source_title,aliases_original:['Am Tage aller Seelen']}}));
for(const query of ['Am Tage aller Seelen','Am Tage aller Seelen D343']) {
 assert.equal(scores.filter(item=>context.matchesSearch(item,query)).length,2);
}
assert(!context.matchesSearch(scores[0],'Am Tage aller Seelen D3430'));
""")


class CycleContinuationTest(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads((MANIFEST.parent / 'round-2/manifest.json').read_text(encoding='utf-8'))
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

    def test_cycles_preserve_prior_batch_and_do_not_create_missing_song(self):
        after, changes = updater.plan_updates(self.before, self.manifest)
        self.assertEqual(len(changes), 38)
        self.assertEqual(len(after), len(self.before))
        selected = {change['public_id'] for change in changes}
        for old, new in zip(self.before, after):
            if old['public_id'] not in selected:
                self.assertEqual(old, new)
            else:
                self.assertEqual({k: v for k, v in old.items() if k not in {'title', 'work', 'bilingual_title'}},
                                 {k: v for k, v in new.items() if k not in {'title', 'work', 'bilingual_title'}})
        songs = [row for row in after if row['public_id'] in selected
                 and row.get('bilingual_title', {}).get('catalog_number', '').startswith('D. 795 No.')]
        self.assertEqual(len(songs), 19)
        self.assertNotIn('D. 795 No. 9', [row['bilingual_title']['catalog_number'] for row in songs])
        winter = [row for row in after if row.get('bilingual_title', {}).get('catalog_number', '').startswith('D. 911 No.')]
        self.assertEqual({row['bilingual_title']['catalog_number'] for row in winter},
                         {f'D. 911 No. {i}' for i in range(1, 25)})
        corrected = next(row for row in songs if row['bilingual_title']['catalog_number'] == 'D. 795 No. 13')
        self.assertTrue(corrected['title'].startswith('Mit dem'))
        self.assertIn('Mid dem', corrected['bilingual_title']['source_title'])
        self.assertFalse(updater.plan_updates(after, self.manifest)[1])

    def test_work_corrections_are_bounded_and_conflict_checked(self):
        updated, changes = updater.plan_updates(self.before, self.manifest)
        corrections = {row['public_id'] for row in self.manifest['work_corrections']}
        for change in changes:
            if change['public_id'] in corrections:
                expected = dict(change['before'], work='')
                self.assertEqual(change['after'], expected)
        for key in ('title', 'filename', 'language', 'work'):
            with self.subTest(key=key):
                before = copy.deepcopy(self.before)
                row = next(row for row in before if row['public_id'] in corrections)
                row[key] = 'independent edit'
                with self.assertRaises(ValueError):
                    updater.plan_updates(before, self.manifest)


if __name__ == '__main__':
    unittest.main()
