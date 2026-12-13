"""Exercise real PDFs and isolated catalogs; no test data reaches production R2."""
from __future__ import annotations

import copy
import io
import json
import os
import tempfile
import unittest
import uuid
from functools import wraps
from pathlib import Path
from unittest import mock

import pymupdf
from flask import Flask, flash, redirect, render_template, request, session
from werkzeug.datastructures import FileStorage

import literature_store as store_module
from literature_admin import document_fields, register_literature_admin
from literature_store import LiteratureError, LiteratureStore, atomic_bytes, encoded, fingerprint
from tools.validate_literature import validate

ROOT = Path(__file__).resolve().parents[1]


def pdf_bytes(label='First edition', large=False):
    with pymupdf.open() as document:
        for n in range(2):
            page = document.new_page()
            page.insert_text((70, 100), f'{label} / page {n+1}', fontsize=20)
        document.set_metadata(dict(title=label, author='Embedded information must be checked'))
        document.set_toc([[1, 'Chapter one', 1], [1, 'Chapter two', 2]])
        if large:
            document.embfile_add('padding.bin', os.urandom(26*1024*1024))
        return document.tobytes()


class LiteratureAdminTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        schema = json.loads((ROOT/'literature.json').read_text(encoding='utf-8'))
        schema['documents'] = []
        atomic_bytes(self.root/'literature.json', encoded(schema))
        atomic_bytes(self.root/'logs.json', encoded([dict(type='add', msg='Existing history')]))
        atomic_bytes(self.root/'data.json', encoded([dict(id=1, public_id=str(uuid.uuid4()), title='Old score', composer='Wolfgang Amadeus Mozart/莫扎特')]))
        atomic_bytes(self.root/'storage-manifest.json', encoded(dict(entries=[])))
        atomic_bytes(self.root/'site-config.json', encoded(dict(scoreStorage=dict(baseUrl='https://files.example.test'))))
        (self.root/'js').mkdir()
        (self.root/'js/composer-index.js').write_text((ROOT/'js/composer-index.js').read_text(encoding='utf-8'), encoding='utf-8')
        self.store = LiteratureStore(self.root)
        self.original_scores = (self.root/'data.json').read_bytes()
        self.original_manifest = (self.root/'storage-manifest.json').read_bytes()
        self.pdf = pdf_bytes()
        self.uploaded = []

    def upload(self, content=None, name='Music history.pdf'):
        return FileStorage(stream=io.BytesIO(content or self.pdf), filename=name)

    def publisher(self, root, pairs):
        self.assertEqual(root, self.root)
        for document, path in pairs:
            self.assertEqual(store_module.score_storage.file_sha256(path), document['sha256'])
            self.assertEqual(document['storage_key'], f'literature/{document["id"][:2]}/{document["id"]}.pdf')
            self.uploaded.append(document['id'])

    def stage(self, **kwargs):
        return self.store.stage([self.upload()], **kwargs)

    def fields(self, row, **updates):
        value = dict(include=True, title=row['title'], original_title='', authors=[dict(name='Author A', role='作者')],
                     translators=[], related_composers=[], document_type='book', subjects=['musicology'],
                     languages='汉语', tags='音乐史、研究', publisher='', year='', edition='', isbn='',
                     purpose='', summary='', notes='', text_status=row['text_status'], contents=row['contents'],
                     is_translation=False, work_id='new', cover_page=1)
        value.update(updates)
        return value

    def publish(self, batch=None, **updates):
        batch = batch or self.stage()
        forms = {row['id']:self.fields(row, **updates) for row in batch['files']}
        ids = self.store.publish(batch['id'], forms, publisher=self.publisher)
        return self.store.document(ids[0]), batch, forms

    def assert_scores_preserved(self):
        self.assertEqual((self.root/'data.json').read_bytes(), self.original_scores)
        self.assertEqual((self.root/'storage-manifest.json').read_bytes(), self.original_manifest)

    def test_real_pdf_cover_pages_and_bookmarks(self):
        batch = self.stage()
        row = batch['files'][0]
        self.assertEqual(row['page_count'], 2)
        self.assertEqual(row['contents'][1]['pdf_page'], 2)
        self.assertIn('must be checked', row['embedded_author'])
        cover1 = self.store.preview_cover(batch['id'], row['id'], 1).read_bytes()
        cover2 = self.store.preview_cover(batch['id'], row['id'], 2).read_bytes()
        self.assertTrue(cover1.startswith(b'\xff\xd8'))
        self.assertNotEqual(cover1, cover2)
        self.assertEqual(self.store.read()['documents'], [])
        self.assert_scores_preserved()

    def test_pdf_larger_than_twenty_five_megabytes_is_accepted(self):
        content = pdf_bytes(large=True)
        self.assertGreater(len(content), 25*1024*1024)
        batch = self.store.stage([self.upload(content)], max_bytes=40*1024*1024)
        self.assertEqual(len(batch['files']), 1)
        self.assertEqual(batch['files'][0]['file_size'], len(content))

    def test_dedup_within_batch_active_library_and_trash(self):
        batch = self.store.stage([self.upload(), self.upload(name='A copy.pdf')])
        self.assertEqual(len(batch['files']), 1)
        self.assertEqual(batch['skipped'][0]['existing']['kind'], 'batch')
        document, _, _ = self.publish(batch)
        duplicate = self.stage()
        self.assertEqual(duplicate['files'], [])
        self.assertEqual(duplicate['skipped'][0]['existing']['kind'], 'literature')
        self.store.delete(document['id'], fingerprint(document))
        duplicate = self.stage()
        self.assertEqual(duplicate['skipped'][0]['existing']['kind'], 'trash')

    def test_exact_existing_score_is_not_imported_as_literature(self):
        score = json.loads((self.root/'data.json').read_bytes())[0]
        digest = store_module.hashlib.sha256(self.pdf).hexdigest()
        atomic_bytes(self.root/'storage-manifest.json', encoded(dict(entries=[dict(public_id=score['public_id'], sha256=digest)])))
        self.assertEqual(self.stage()['skipped'][0]['existing']['kind'], 'score')

    def test_corrupt_disguised_and_password_protected_pdfs_are_rejected(self):
        with pymupdf.open(stream=self.pdf, filetype='pdf') as source:
            encrypted = source.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw='password', owner_pw='owner')
        for content, name in [(b'<html>not a PDF</html>', 'bad.pdf'), (b'%PDF-1.7\ngarbage', 'broken.pdf'), (self.pdf, 'file.txt'), (encrypted, 'locked.pdf')]:
            batch = self.store.stage([self.upload(content, name)])
            self.assertEqual(batch['files'], [])
            self.assertEqual(len(batch['skipped']), 1)

    def test_failed_network_keeps_pdf_and_metadata_without_catalog_changes(self):
        batch = self.stage(); row = batch['files'][0]
        before = [(self.root/name).read_bytes() for name in ['literature.json', 'logs.json']]
        fields = {row['id']:self.fields(row, title='Keep this title')}
        with self.assertRaises(LiteratureError):
            self.store.publish(batch['id'], fields, publisher=mock.Mock(side_effect=LiteratureError('Network unavailable')))
        self.assertEqual(before, [(self.root/name).read_bytes() for name in ['literature.json', 'logs.json']])
        self.assertEqual(self.store.batch(batch['id'])['drafts'][row['id']]['title'], 'Keep this title')
        self.assertTrue((self.store.batch_path(batch['id'])/(row['id']+'.pdf')).is_file())
        self.assertEqual(self.store.read()['documents'], [])

    def test_success_and_retry_preserve_original_bytes_and_old_history(self):
        document, batch, fields = self.publish()
        self.assertEqual(self.store.local_pdf(document['id']).read_bytes(), self.pdf)
        self.assertEqual(validate(self.store.read(), self.root), [])
        self.assertIsNone(document['publisher']); self.assertIsNone(document['year'])
        self.assertEqual(document['edition'], '版本未核')
        logs = (self.root/'logs.json').read_bytes()
        self.assertEqual(self.store.publish(batch['id'], fields, publisher=self.publisher), [document['id']])
        self.assertEqual((self.root/'logs.json').read_bytes(), logs)
        self.assertEqual(len(self.uploaded), 1)
        self.assert_scores_preserved()

    def test_versions_and_translator_roles_are_independent(self):
        first, _, _ = self.publish()
        second_batch = self.store.stage([self.upload(pdf_bytes('Second edition'), 'Second.pdf')], work_id=first['work_id'])
        second, _, _ = self.publish(second_batch, work_id=first['work_id'], edition='第2版',
                                    translators=[dict(name='Translator', role='译者')], is_translation=True,
                                    related_composers=[dict(name='莫扎特')])
        self.assertNotEqual(first['id'], second['id'])
        self.assertEqual(first['work_id'], second['work_id'])
        self.assertEqual(second['authors'][0]['name'], 'Author A')
        self.assertEqual(second['translators'][0]['name'], 'Translator')
        self.assertEqual(second['related_composers'][0]['id'], 'wolfgang-amadeus-mozart')
        self.assertTrue(second['related_composers'][0]['has_scores'])

    def test_batch_version_links_and_cycles(self):
        batch = self.store.stage([self.upload(), self.upload(pdf_bytes('A translation'), 'Translation.pdf')])
        first, second = batch['files']
        forms = {r['id']:self.fields(r) for r in batch['files']}
        forms[first['id']]['work_id'] = 'draft/'+second['id']
        forms[second['id']]['work_id'] = 'draft/'+first['id']
        with self.assertRaisesRegex(LiteratureError, '循环'):
            self.store.publish(batch['id'], forms, publisher=self.publisher)
        self.assertEqual(self.uploaded, [])
        forms[first['id']]['work_id'] = 'new'
        self.store.publish(batch['id'], forms, publisher=self.publisher)
        self.assertEqual(len({d['work_id'] for d in self.store.read()['documents']}), 1)

    def test_invalid_year_subject_and_page_never_upload(self):
        batch = self.stage(); row = batch['files'][0]
        for change in [dict(year='180'), dict(subjects=[]), dict(subjects=['bad']), dict(cover_page=3), dict(contents=[dict(title='Bad',pdf_page=0)])]:
            with self.assertRaises(LiteratureError):
                self.store.publish(batch['id'], {row['id']:self.fields(row, **change)}, publisher=self.publisher)
        self.assertEqual(self.uploaded, [])

    def test_edit_changes_only_selected_version_and_detects_stale_form(self):
        document, _, _ = self.publish()
        token = fingerprint(document)
        fields = document_fields(document); fields.update(title='Updated title', cover_page=2)
        old_cover = (self.root/document['cover']).read_bytes()
        updated = self.store.edit(document['id'], fields, token)
        self.assertEqual(updated['title'], 'Updated title')
        self.assertNotEqual((self.root/document['cover']).read_bytes(), old_cover)
        with self.assertRaisesRegex(LiteratureError, '修改'):
            self.store.edit(document['id'], fields, token)
        self.assert_scores_preserved()

    def test_delete_restore_keeps_pdf_cover_and_original_version_metadata(self):
        document, _, _ = self.publish()
        pdf = self.store.local_pdf(document['id']).read_bytes()
        cover = (self.root/document['cover']).read_bytes()
        self.store.delete(document['id'], fingerprint(document))
        self.assertEqual(self.store.read()['documents'], [])
        self.assertEqual(len(self.store.trash_entries()), 1)
        with self.assertRaises(LiteratureError):
            self.store.restore(document['id'], verifier=mock.Mock(side_effect=LiteratureError('Unavailable')))
        self.assertEqual(self.store.read()['documents'], [])
        self.store.restore(document['id'], verifier=mock.Mock())
        self.assertEqual(self.store.document(document['id']), document)
        self.assertEqual(self.store.trash_entries(), [])
        self.assertEqual(self.store.local_pdf(document['id']).read_bytes(), pdf)
        self.assertEqual((self.root/document['cover']).read_bytes(), cover)
        self.assert_scores_preserved()

    def test_failed_log_write_rolls_back_catalog_and_cover(self):
        document, _, _ = self.publish()
        before = {name:(self.root/name).read_bytes() for name in ['literature.json', 'logs.json', document['cover']]}
        fields = document_fields(document); fields.update(title='Should roll back', cover_page=2)
        original_write = store_module.atomic_bytes
        failed = False
        def fail_once(path, content):
            nonlocal failed
            if Path(path) == self.root/'logs.json' and not failed:
                failed = True
                raise OSError('Simulated disk error')
            return original_write(path, content)
        with mock.patch.object(store_module, 'atomic_bytes', side_effect=fail_once), self.assertRaises(OSError):
            self.store.edit(document['id'], fields, fingerprint(document))
        for name, content in before.items():
            self.assertEqual((self.root/name).read_bytes(), content)

    def test_concurrent_catalog_edit_is_not_overwritten(self):
        batch = self.stage(); row = batch['files'][0]
        def concurrent_change(root, pairs):
            data = self.store.read(); data['external_change'] = True
            atomic_bytes(self.root/'literature.json', encoded(data))
        with self.assertRaisesRegex(LiteratureError, '变化'):
            self.store.publish(batch['id'], {row['id']:self.fields(row)}, publisher=concurrent_change)
        self.assertTrue(self.store.read()['external_change'])
        self.assertEqual(self.store.read()['documents'], [])

    def test_publication_status_and_cover_roll_back_with_failed_log(self):
        batch=self.stage();row=batch['files'][0]
        original_write=store_module.atomic_bytes
        failed=False
        def fail_once(path,content):
            nonlocal failed
            if Path(path)==self.root/'logs.json' and not failed:
                failed=True
                raise OSError('Disk error')
            return original_write(path,content)
        with mock.patch.object(store_module,'atomic_bytes',side_effect=fail_once),self.assertRaises(OSError):
            self.store.publish(batch['id'],{row['id']:self.fields(row)},publisher=self.publisher)
        self.assertEqual(self.store.read()['documents'],[])
        self.assertEqual(self.store.batch(batch['id'])['status'],'review')
        self.assertFalse((self.root/f'img/literature/{row["id"]}.jpg').exists())

    def test_path_traversal_and_out_of_range_cover_are_rejected(self):
        batch = self.stage()
        with self.assertRaises(LiteratureError): self.store.batch_path('../outside')
        with self.assertRaises(LiteratureError): self.store.local_pdf('../../file')
        with self.assertRaises(LiteratureError): self.store.preview_cover(batch['id'], batch['files'][0]['id'], 0)

    def client_app(self):
        app = Flask('literature-test', template_folder=str(ROOT/'templates'))
        app.config.update(SECRET_KEY='test-only', TESTING=True, LITERATURE_UPLOAD_MAX_MB=40, LITERATURE_UPLOAD_MAX_FILES=20)
        app.jinja_env.globals['csrf_token'] = lambda:'test-only'
        def authenticated(fn):
            @wraps(fn)
            def check(*args, **kwargs):
                if not session.get('logged_in'):return redirect('/login')
                return fn(*args, **kwargs)
            return check
        register_literature_admin(app, root_provider=lambda:self.root,
            render_page=lambda **context:render_template('admin_literature.html', **context),
            login_required=authenticated, write_locked=lambda f:f)
        return app.test_client()

    def test_all_screens_and_private_uploads_require_authentication(self):
        batch = self.stage(); row = batch['files'][0]; client = self.client_app()
        for path in ['/literature', '/literature/upload', '/literature/trash', f'/literature/uploads/{batch["id"]}', f'/literature/uploads/{batch["id"]}/{row["id"]}/pdf']:
            response = client.get(path)
            self.assertEqual(response.status_code, 302)
            self.assertEqual(response.location, '/login')

    def test_real_upload_review_form_escapes_untrusted_metadata(self):
        client = self.client_app()
        with client.session_transaction() as s:s['logged_in'] = True
        response = client.post('/literature/upload', data={'files':(io.BytesIO(self.pdf), '<script>alert(1)</script>.pdf')}, content_type='multipart/form-data')
        self.assertEqual(response.status_code, 302)
        review = client.get(response.location)
        self.assertEqual(review.status_code, 200)
        self.assertNotIn(b'<script>alert(1)</script>', review.data)
        self.assertIn(b'data-metadata-card', review.data)
        self.assertIn('未核'.encode(), review.data)
        self.assertEqual(self.store.read()['documents'], [])

    def test_management_edit_and_trash_render_existing_records(self):
        document, _, _ = self.publish()
        client = self.client_app()
        with client.session_transaction() as s:s['logged_in'] = True
        for path in ['/literature', f'/literature/{document["id"]}/edit', '/literature/trash', '/literature/upload']:
            self.assertEqual(client.get(path).status_code, 200)
        self.assertEqual(client.get(f'/literature?work_id={document["work_id"]}').status_code, 200)

    def test_managed_cover_preview_checks_page_and_keeps_published_cover(self):
        document, _, _ = self.publish()
        original=(self.root/document['cover']).read_bytes()
        client=self.client_app()
        with client.session_transaction() as session:session['logged_in']=True
        response=client.get(f'/literature/{document["id"]}/cover?page=2')
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.mimetype,'image/jpeg')
        self.assertNotEqual(response.data,original)
        self.assertEqual((self.root/document['cover']).read_bytes(),original)
        response.close()
        self.assertEqual(client.get(f'/literature/{document["id"]}/cover?page=0').status_code,404)

    def test_unreadable_catalog_is_reported_without_replacing_it(self):
        client=self.client_app()
        with client.session_transaction() as session:session['logged_in']=True
        (self.root/'literature.json').write_text('broken json',encoding='utf8')
        response=client.get('/literature')
        self.assertEqual(response.status_code,404)
        self.assertIn('目录无法读取'.encode(),response.data)
        self.assertEqual((self.root/'literature.json').read_text(encoding='utf-8'),'broken json')

    def test_http_review_save_edit_delete_and_restore(self):
        client = self.client_app()
        with client.session_transaction() as s:s['logged_in'] = True
        response = client.post('/literature/upload', data={'files':(io.BytesIO(self.pdf), 'A book.pdf')}, content_type='multipart/form-data')
        batch_id = response.location.rsplit('/', 1)[1]
        row = self.store.batch(batch_id)['files'][0]
        def payload(fields):
            prefix=row['id']+'_'
            data={prefix+k:v for k,v in fields.items() if isinstance(v,(str,int)) and not isinstance(v,bool)}
            if fields.get('is_translation'):data[prefix+'is_translation']='on'
            data[prefix+'subjects']=fields['subjects']
            data[prefix+'include']='on'
            for kind in ['authors','translators','related_composers']:
                data[prefix+kind+'_name']=[p['name'] for p in fields[kind]]
                data[prefix+kind+'_role']=[p.get('role','') for p in fields[kind]]
            data[prefix+'contents_title']=[p['title'] for p in fields['contents']]
            data[prefix+'contents_page']=[str(p['pdf_page']) for p in fields['contents']]
            return data
        fields=self.fields(row, title='<img src=x onerror=alert(1)>', summary='<script>unsafe()</script>')
        with mock.patch.object(store_module,'publish_pdfs',side_effect=self.publisher):
            response=client.post(response.location,data=payload(fields),follow_redirects=True)
        self.assertEqual(response.status_code,200)
        self.assertNotIn(b'<img src=x onerror=',response.data)
        document=self.store.document(row['id'])
        edit=client.get(f'/literature/{row["id"]}/edit')
        self.assertNotIn(b'<script>unsafe()</script>',edit.data)
        self.assertIn(b'&lt;script&gt;unsafe()',edit.data)
        fields.update(title='Corrected title')
        values=payload(fields);values['version_token']=fingerprint(document)
        self.assertEqual(client.post(f'/literature/{row["id"]}/edit',data=values).status_code,302)
        document=self.store.document(row['id'])
        client.post(f'/literature/{row["id"]}/delete',data={'version_token':fingerprint(document)})
        self.assertEqual(self.store.read()['documents'],[])
        with mock.patch.object(store_module,'verify_public_pdf'):
            self.assertEqual(client.post(f'/literature/{row["id"]}/restore').status_code,302)
        self.assertEqual(self.store.document(row['id'])['title'],'Corrected title')
        self.assert_scores_preserved()

    def test_conflicting_remote_pdf_is_never_overwritten(self):
        from tools.sync_object_storage import ObjectState
        batch=self.stage();row=batch['files'][0]
        d=dict(id=row['id'],storage_key=f'literature/{row["id"][:2]}/{row["id"]}.pdf',file_size=row['file_size'],sha256=row['sha256'])
        with mock.patch.object(store_module.score_storage,'_configuration',return_value=type('Config',(),{})()), mock.patch.object(store_module,'S3Target') as target, mock.patch.object(store_module.score_storage,'publish_entries') as publish:
            target.return_value.inspect.return_value=ObjectState('different')
            with self.assertRaisesRegex(LiteratureError,'未覆盖'):
                store_module.publish_pdfs(self.root,[(d,self.store.batch_path(batch['id'])/(row['id']+'.pdf'))])
            publish.assert_not_called()


class PublicPdfVerificationTest(unittest.TestCase):
    def test_public_content_not_only_storage_metadata_is_verified(self):
        content = b'%PDF-1.4\ncomplete test document'
        document = dict(storage_key='literature/ab/example.pdf', file_size=len(content), sha256=store_module.hashlib.sha256(content).hexdigest())
        class Response(io.BytesIO):
            status=200
        with mock.patch.object(store_module, 'urlopen', return_value=Response(content)):
            store_module.verify_public_pdf('https://example.test', document)
        with mock.patch.object(store_module, 'urlopen', side_effect=lambda *a, **kw:Response(content[:-1])), mock.patch.object(store_module.time, 'sleep'), self.assertRaises(LiteratureError):
            store_module.verify_public_pdf('https://example.test', document)


if __name__ == '__main__':unittest.main()
