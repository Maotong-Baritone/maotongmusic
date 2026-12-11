import copy
import io
import json
import tempfile
import unittest
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from botocore.exceptions import ClientError

import website_sync as sync


class MemoryS3:
    def __init__(self):
        self.objects = {}; self.head_calls = []; self.put_calls = []; self.before_put = None

    def get_object(self, *, Bucket, Key):
        if Key not in self.objects:
            raise ClientError({'Error': {'Code': 'NoSuchKey'}}, 'GetObject')
        value = self.objects[Key]
        return dict(Body=io.BytesIO(value['Body']), ETag='"' + sync.digest(value['Body']) + '"')

    def put_object(self, **kwargs):
        if self.before_put:
            self.before_put(kwargs)
        key = kwargs['Key']; self.put_calls.append(key)
        existing = self.objects.get(key)
        etag = '"' + sync.digest(existing['Body']) + '"' if existing else None
        if (kwargs.get('IfNoneMatch') == '*' and existing) or ('IfMatch' in kwargs and kwargs['IfMatch'] != etag):
            raise ClientError({'Error': {'Code': 'PreconditionFailed'}}, 'PutObject')
        self.objects[key] = dict(kwargs)

    def head_object(self, *, Bucket, Key):
        self.head_calls.append(Key)
        value = self.objects[Key]
        return dict(ContentLength=len(value['Body']), Metadata=value.get('Metadata', {}))


class WebsiteSyncTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name); (self.root / 'scores/艺术歌曲').mkdir(parents=True)
        (self.root / 'lyrics').mkdir(); self.client = MemoryS3()
        self.target = SimpleNamespace(client=self.client, bucket='test')
        self.rows = []; entries = []
        for n in range(2):
            identifier = str(uuid.uuid4()); body = b'%PDF-1.4\n' + str(n).encode() + b'\n%%EOF'
            filename = f'艺术歌曲/{identifier}.pdf'; path = self.root / 'scores' / filename; path.write_bytes(body)
            key = f'scores/{identifier[:2]}/{identifier}.pdf'; sha = sync.digest(body)
            self.rows.append(dict(id=n+1, public_id=identifier, title=f'歌曲{n}', composer='测试作曲家',
                                  category='艺术歌曲', language='汉语', filename=filename, has_lyrics=n == 0))
            entries.append(dict(public_id=identifier, storage_key=key, file_size=len(body), sha256=sha))
            self.client.objects[key] = dict(Body=body, Metadata={'sha256': sha})
        self.write('data.json', self.rows)
        self.write('logs.json', [dict(msg='历史更新', date='2026-01-01')])
        self.write('literature.json', dict(schema_version=1, subjects=[], document_types=[], documents=[]))
        self.write('storage-manifest.json', dict(entries=entries))
        self.write('site-config.json', dict(scoreStorage=dict(baseUrl='https://scores.test')))
        self.write('lyrics/1.json', dict(original='原文', translation='译文'))
        (self.root / '.env').write_text('PRIVATE_SENTINEL=never-publish', encoding='utf-8')

    def write(self, name, value):
        (self.root / name).write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')

    def verify(self, url, content):
        from urllib.parse import urlsplit
        key = urlsplit(url).path.lstrip('/')
        self.assertEqual(self.client.objects[key]['Body'], content)

    def publish(self, **kwargs):
        return sync.publish(self.root, target=self.target, verifier=kwargs.pop('verifier', self.verify), **kwargs)

    def pointer(self):
        return json.loads(self.client.objects[sync.POINTER_KEY]['Body'])

    def test_archived_pdf_is_rechecked_then_published_without_a_local_copy(self):
        self.publish()
        row = self.rows[0]
        key = sync.score_storage.storage_key_for(row['public_id'])
        (self.root / 'scores' / row['filename']).unlink()
        row['title'] = '已归档乐谱的新标题'
        self.write('data.json', self.rows)
        previous = self.pointer()
        metadata = self.client.objects[key]['Metadata']
        self.client.objects[key]['Metadata'] = {}
        with self.assertRaises(sync.WebsiteSyncError):
            self.publish()
        self.assertEqual(self.pointer(), previous)
        self.client.objects[key]['Metadata'] = metadata
        self.client.head_calls.clear()
        receipt = self.publish()
        self.assertEqual(self.client.head_calls, [key])
        self.assertNotIn(row['public_id'], receipt['local_pdfs'])
        self.assertIn(key, receipt['remote_pdfs'])

    def test_comment_pilot_updates_pointer_without_reuploading_catalog(self):
        first = self.publish()
        score_id = self.rows[0]['public_id']
        with patch.object(sync, 'COMMENT_PILOT_IDS', (score_id,)):
            self.assertFalse(sync.local_status(self.root)['synced'])
            self.client.put_calls.clear()
            added = self.publish()
            self.assertEqual(added['revision'], first['revision'])
            self.assertEqual(self.client.put_calls, [sync.POINTER_KEY])
            self.assertEqual(self.pointer()['comment_score_ids'], [score_id])
            self.write('data.json', self.rows[1:])
            self.publish()
            self.assertEqual(self.pointer()['comment_score_ids'], [])

    def test_comment_scope_release_uses_published_scores_while_local_edits_are_pending(self):
        original = self.publish()
        score_id = self.rows[0]['public_id']
        self.write('data.json', self.rows[1:])
        self.client.put_calls.clear()
        with patch.object(sync, 'COMMENT_PILOT_IDS', (score_id,)):
            result = sync.publish_comment_scope(self.root, target=self.target, verifier=self.verify)
            self.assertEqual(result['comment_score_ids'], [score_id])
            self.assertEqual(result['revision'], original['revision'])
            self.assertEqual(self.client.put_calls, [sync.POINTER_KEY])
            self.assertFalse(sync.local_status(self.root)['synced'])

    def test_delete_switches_one_complete_version_without_removing_pdfs(self):
        first = self.publish(); first_key = self.pointer()['key']
        self.assertEqual(first['status'], 'verified_live'); self.assertTrue(sync.local_status(self.root)['synced'])
        self.assertEqual(len(self.client.head_calls), 2)
        self.write('data.json', self.rows[:1]); self.write('logs.json', [dict(msg='删除重复曲目')])
        self.assertFalse(sync.local_status(self.root)['synced'])
        second = self.publish(); current = self.pointer()
        self.assertNotEqual(first['revision'], second['revision']); self.assertEqual(second['score_count'], 1)
        bundle = json.loads(self.client.objects[current['key']]['Body'])
        self.assertEqual(bundle['scores'], self.rows[:1]); self.assertEqual(bundle['logs'], [dict(msg='删除重复曲目')])
        self.assertEqual(bundle['lyrics']['1']['translation'], '译文')
        self.assertNotIn('PRIVATE_SENTINEL', self.client.objects[current['key']]['Body'].decode())
        self.assertIn(first_key, self.client.objects)
        self.assertEqual(len(self.client.head_calls), 2, 'unchanged PDFs should use verified receipt')
        self.assertEqual(sum(k.endswith('.pdf') for k in self.client.objects), 2)

    def test_failed_snapshot_upload_or_public_verification_preserves_live_pointer(self):
        self.publish(); original = copy.deepcopy(self.client.objects[sync.POINTER_KEY])
        self.rows[0]['title'] = '已修改'; self.write('data.json', self.rows)
        def fail_upload(kwargs):
            if '/releases/' in kwargs['Key']:raise OSError('simulated upload failure')
        self.client.before_put = fail_upload
        with self.assertRaises(OSError):self.publish()
        self.assertEqual(self.client.objects[sync.POINTER_KEY], original)
        self.client.before_put = None
        with self.assertRaises(sync.WebsiteSyncError):
            self.publish(verifier=lambda *args: (_ for _ in ()).throw(sync.WebsiteSyncError('public verification failed')))
        self.assertEqual(self.client.objects[sync.POINTER_KEY], original)
        self.assertFalse(sync.local_status(self.root)['synced'])

    def test_local_edit_during_upload_does_not_publish_a_stale_snapshot(self):
        self.publish(); original = copy.deepcopy(self.client.objects[sync.POINTER_KEY])
        self.rows[0]['title'] = '修改甲'; self.write('data.json', self.rows)
        def edit(url, content):
            self.verify(url, content)
            self.rows[0]['title'] = '修改乙'; self.write('data.json', self.rows)
        with self.assertRaisesRegex(sync.WebsiteSyncError, '发生变化'):self.publish(verifier=edit)
        self.assertEqual(self.client.objects[sync.POINTER_KEY], original)

    def test_modified_pdf_and_unverified_remote_pdf_are_blocked(self):
        self.client.objects[next(k for k in self.client.objects if k.endswith('.pdf'))]['Metadata']['sha256'] = '0'*64
        with self.assertRaises(sync.WebsiteSyncError):self.publish()
        self.assertNotIn(sync.POINTER_KEY, self.client.objects)
        (self.root/'scores'/self.rows[0]['filename']).write_bytes(b'changed PDF')
        with self.assertRaises(sync.WebsiteSyncError):self.publish()

    def test_existing_wordless_etude_can_keep_its_optional_blank_language(self):
        self.rows[0].update(title='Vocalise-Etude', language='')
        self.write('data.json', self.rows)
        self.assertEqual(self.publish()['score_count'], 2)
        self.rows[0]['language'] = 'invalid-language'
        self.write('data.json', self.rows)
        with self.assertRaisesRegex(sync.WebsiteSyncError, '语言'):self.publish()

    def test_concurrent_publish_cannot_overwrite_another_live_version(self):
        self.publish(); self.rows[0]['title'] = '本地新版本'; self.write('data.json', self.rows)
        other = dict(schema_version=1, revision='a'*64, key='website/releases/'+'a'*64+'.json')
        def race(kwargs):
            if kwargs['Key'] == sync.POINTER_KEY:self.client.objects[sync.POINTER_KEY] = dict(Body=sync.encoded(other))
        self.client.before_put = race
        with self.assertRaises(ClientError):self.publish()
        self.assertEqual(self.pointer(), other)
        self.client.before_put = None
        with self.assertRaisesRegex(sync.WebsiteSyncError, '其他发布者'):self.publish()

    def test_retry_after_pointer_committed_but_verification_failed(self):
        def fail_pointer(url, content):
            if 'current.json' in url:raise sync.WebsiteSyncError('temporary public failure')
            self.verify(url, content)
        with self.assertRaises(sync.WebsiteSyncError):self.publish(verifier=fail_pointer)
        self.assertFalse(sync.local_status(self.root)['synced'])
        receipt = self.publish()
        self.assertTrue(receipt['unchanged']); self.assertTrue(sync.local_status(self.root)['synced'])
        puts = len(self.client.put_calls); self.publish(); self.assertEqual(len(self.client.put_calls), puts)

    def test_second_publisher_is_rejected_while_lock_is_held(self):
        with sync.publication_lock(self.root):
            with self.assertRaisesRegex(sync.WebsiteSyncError, '正在进行'):self.publish()

    def test_new_literature_cover_is_published_and_cover_edit_changes_revision(self):
        import base64
        from PIL import Image
        identifier = str(uuid.uuid4())
        cover = self.root / f'img/literature/{identifier}.jpg'
        cover.parent.mkdir(parents=True)
        Image.new('RGB', (2, 2), 'white').save(cover)
        body = b'%PDF-literature'
        key = f'literature/{identifier[:2]}/{identifier}.pdf'
        self.client.objects[key] = dict(Body=body, Metadata={'sha256': sync.digest(body)})
        document = dict(id=identifier, title='新文献', authors=[dict(id='author', name='Author')],
                        translators=[], related_composers=[], edition='原版', publisher=None, year=None,
                        document_type='book', subjects=['reference'], is_translation=False,
                        page_count=1, file_size=len(body), sha256=sync.digest(body), storage_key=key,
                        cover=cover.relative_to(self.root).as_posix(), languages=['德语'], tags=[], contents=[])
        self.write('literature.json', dict(schema_version=1, subjects=[dict(id='reference')],
                                         document_types=[dict(id='book')], documents=[document]))
        first = self.publish()
        bundle = json.loads(self.client.objects[self.pointer()['key']]['Body'])
        embedded = bundle['literature']['documents'][0]['cover']
        self.assertEqual(base64.b64decode(embedded.split(',', 1)[1]), cover.read_bytes())
        Image.new('RGB', (2, 2), 'black').save(cover)
        self.assertFalse(sync.local_status(self.root)['synced'])
        second = self.publish()
        self.assertNotEqual(first['revision'], second['revision'])
        self.assertEqual(json.loads((self.root/'literature.json').read_text(encoding='utf-8'))['documents'][0]['cover'], document['cover'])
        # An edited cover during publication must not switch the live pointer.
        original = copy.deepcopy(self.client.objects[sync.POINTER_KEY])
        Image.new('RGB', (2, 2), 'red').save(cover)
        def change_cover(url, content):
            self.verify(url, content)
            Image.new('RGB', (2, 2), 'blue').save(cover)
        with self.assertRaisesRegex(sync.WebsiteSyncError, '发生变化'):
            self.publish(verifier=change_cover)
        self.assertEqual(self.client.objects[sync.POINTER_KEY], original)


if __name__ == '__main__':unittest.main()
