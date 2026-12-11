from __future__ import annotations

import hashlib
import io
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError, URLError

import pymupdf as fitz
import cloud_submissions as cloud
import submission_store as store


class FakeCloud:
    def __init__(self, row, pdf):
        self.row, self.pdf = row, pdf
        self.calls = []
        self.fail_ack = False

    def request(self, path, *, payload=None):
        self.calls.append((path, payload))
        if path == '/api/admin/inbox':
            return {'submissions': [self.row]}
        if path.endswith('/ack') and self.fail_ack:
            raise cloud.CloudSubmissionError('模拟网络中断')
        return {'ok': True}

    def open(self, path):
        return io.BytesIO(self.pdf)


class CloudSubmissionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        original_database = store.database
        self.patch = mock.patch.object(store, 'database', lambda *a, **kw: original_database(self.root / 'test.db'))
        self.patch.start()
        store.init_database()
        with fitz.open() as doc:
            doc.new_page().insert_text((72,72), 'Private upload integration fixture')
            self.pdf = doc.tobytes()
        self.identifier = str(uuid.uuid4())
        self.row = {'id': self.identifier, 'expected_size': len(self.pdf), 'sha256': hashlib.sha256(self.pdf).hexdigest(),
                    'original_filename': '../../score.pdf', 'uploaded_at': '2026-11-04T00:00:00.000Z',
                    'metadata': {'submitter_name': '测试投稿人', 'submitter_email': 'test@example.com', 'title': '测试曲名',
                                 'composer': '测试作曲家', 'category': '艺术歌曲', 'language': '意大利语',
                                 'source': '本人创作及授权分享', 'description': '附中文译词', 'copyright_confirmed': 1}}
        self.client = FakeCloud(self.row, self.pdf)

    def tearDown(self):
        self.patch.stop()
        self.temp.cleanup()

    def pull(self):
        return cloud.pull(self.root / 'private', {'艺术歌曲'}, client=self.client)

    def test_import_is_private_and_durable_before_ack_and_keeps_original_language(self):
        result = self.pull()
        self.assertEqual(result['imported'], 1)
        self.assertEqual(result['errors'], [])
        row = store.get_submission_by_public_id(self.identifier)
        self.assertEqual(row['status'], 'pending')
        self.assertEqual(row['language'], '意大利语')
        self.assertIn('来源／版本：本人创作及授权分享', row['description'])
        self.assertEqual(row['original_filename'], 'score.pdf')
        self.assertEqual((self.root / 'private' / row['stored_filename']).read_bytes(), self.pdf)
        self.assertFalse((self.root / 'scores').exists())
        self.assertFalse((self.root / 'data.json').exists())
        self.assertTrue(store.get_cloud_link(row['id'])['acknowledged'])

    def test_large_pdf_is_imported_and_size_boundary_matches_cloud(self):
        self.pdf = self.pdf.rstrip()[:-5] + b'\n%' + b'x' * (60 * 1024 * 1024) + b'\n%%EOF\n'
        self.client.pdf = self.pdf
        self.row.update(expected_size=len(self.pdf), sha256=hashlib.sha256(self.pdf).hexdigest())
        result = self.pull()
        self.assertEqual(result['imported'], 1, result['errors'])
        row = store.get_submission_by_public_id(self.identifier)
        self.assertEqual((self.root / 'private' / row['stored_filename']).stat().st_size, len(self.pdf))
        self.row['expected_size'] = 95 * 1024 * 1024
        self.assertEqual(cloud._values(self.row, {'艺术歌曲'})['file_size'], 95 * 1024 * 1024)
        self.row['expected_size'] += 1
        with self.assertRaises(cloud.CloudSubmissionError):
            cloud._values(self.row, {'艺术歌曲'})

    def test_repeated_pull_and_failed_ack_do_not_duplicate_or_lose_a_file(self):
        self.client.fail_ack = True
        first = self.pull()
        self.assertEqual(first['imported'], 1)
        self.assertTrue(first['errors'])
        self.client.fail_ack = False
        second = self.pull()
        self.assertEqual(second['imported'], 0)
        self.assertEqual(second['existing'], 1)
        self.assertEqual(second['errors'], [])
        self.assertEqual(len(store.list_submissions()), 1)
        self.assertEqual(len(list((self.root / 'private').glob('*.pdf'))), 1)

    def test_tampered_or_unreadable_file_is_not_acknowledged(self):
        self.client.pdf = b'changed bytes'
        result = self.pull()
        self.assertEqual(result['imported'], 0)
        self.assertTrue(result['errors'])
        self.assertEqual(store.list_submissions(), [])
        self.assertEqual(list((self.root / 'private').iterdir()), [])
        self.assertFalse(any(path.endswith('/ack') for path, _ in self.client.calls))
        self.client.pdf = b'%PDF-1.4\nnot a readable PDF\n%%EOF\n'
        self.row.update(expected_size=len(self.client.pdf), sha256=hashlib.sha256(self.client.pdf).hexdigest())
        self.assertEqual(self.pull()['imported'], 0)

    def test_review_sync_retries_and_never_undoes_local_rejection(self):
        self.pull()
        row = store.get_submission_by_public_id(self.identifier)
        store.mark_rejected(row['id'], '版本来源需要补充')
        with mock.patch.object(self.client, 'request', side_effect=cloud.CloudSubmissionError('离线')):
            errors = cloud.sync_review_status(client=self.client)
        self.assertTrue(errors)
        self.assertEqual(store.get_submission(row['id'])['status'], 'rejected')
        self.assertTrue(store.get_cloud_link(row['id'])['sync_error'])
        self.assertEqual(cloud.sync_review_status(client=self.client), [])
        self.assertEqual(store.get_cloud_link(row['id'])['synced_status'], 'rejected')
        self.assertFalse(store.get_cloud_link(row['id'])['sync_error'])

    def test_duplicate_catalog_content_is_rejected_without_download(self):
        result = cloud.pull(self.root / 'private', {'艺术歌曲'}, client=self.client, catalog_hashes=[self.row['sha256']])
        self.assertEqual(result['duplicates'], 1)
        self.assertEqual(store.list_submissions(), [])
        self.assertFalse((self.root / 'private').exists())

    def test_metadata_edit_cannot_change_status_file_or_identity(self):
        self.pull()
        row = store.get_submission_by_public_id(self.identifier)
        edited = dict(row, title='已核对曲名', category='艺术歌曲', status='approved', public_id=str(uuid.uuid4()), stored_filename='../bad.pdf')
        store.update_pending_submission(row['id'], edited)
        updated = store.get_submission(row['id'])
        self.assertEqual(updated['title'], '已核对曲名')
        self.assertEqual(updated['status'], 'pending')
        self.assertEqual(updated['stored_filename'], row['stored_filename'])
        store.mark_rejected(row['id'], '待补充')
        with self.assertRaises(ValueError):
            store.update_pending_submission(row['id'], edited)


class CloudConnectionTests(unittest.TestCase):
    def client(self, failure):
        with mock.patch.object(cloud, 'configuration', return_value=('https://upload.example', 'private-test-token-' + 'x' * 40)):
            client = cloud.CloudClient()
        client.opener = mock.Mock()
        client.opener.open.side_effect = failure
        return client

    def test_socket_permission_denial_is_not_reported_as_a_network_outage(self):
        for failure in (URLError(PermissionError(13, 'socket access denied')), PermissionError(13, 'access denied')):
            with self.subTest(failure=type(failure).__name__):
                client = self.client(failure)
                with self.assertRaisesRegex(cloud.CloudSubmissionError, '后台进程的网络访问被运行环境拒绝') as raised:
                    client.request('/api/admin/inbox')
                self.assertNotIn(client.token, str(raised.exception))

    def test_connection_failure_keeps_the_network_message(self):
        with self.assertRaisesRegex(cloud.CloudSubmissionError, '暂时无法连接云端投稿服务'):
            self.client(URLError(ConnectionRefusedError(10061, 'refused'))).request('/api/admin/inbox')

    def test_unauthorized_response_keeps_the_credential_message(self):
        error = HTTPError('https://upload.example/api/admin/inbox', 401, 'Unauthorized', {}, None)
        with self.assertRaisesRegex(cloud.CloudSubmissionError, '云端投稿授权失败'):
            self.client(error).request('/api/admin/inbox')


if __name__ == '__main__':
    unittest.main()
