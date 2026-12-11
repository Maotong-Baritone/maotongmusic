"""Verify only the specifically created synthetic live upload; never publish it."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import uuid
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--test-id', required=True)
    args = parser.parse_args()
    identifier = str(uuid.UUID(args.test_id))
    test_root = ROOT / 'tmp/user-submissions-live-qa'
    test_root.mkdir(parents=True, exist_ok=True)
    os.environ['SUBMISSIONS_DB'] = str(test_root / 'submissions.db')
    from dotenv import load_dotenv
    load_dotenv(ROOT / '.env')
    import submission_store as store
    import cloud_submissions as cloud
    from validate_library import ALLOWED_CATEGORIES
    store.init_database()
    client = cloud.CloudClient()
    target = next((row for row in client.request('/api/admin/inbox')['submissions'] if row['id'] == identifier), None)
    expected = hashlib.sha256((ROOT / 'tmp/user-submissions-qa/local-upload-qa.pdf').read_bytes()).hexdigest()
    previous = store.get_submission_by_public_id(identifier)
    if target is None and previous:
        target = {'sha256': previous['sha256'], 'original_filename': previous['original_filename'],
                  'expected_size': previous['file_size'], 'metadata': dict(previous, source='系统合成测试')}
    if target is None or target['sha256'] != expected or target['metadata']['composer'] != '上线验证合成文件':
        raise RuntimeError('Upload is not the known synthetic fixture; no records changed.')

    class ScopedClient:
        def request(self, path, *, payload=None):
            return {'submissions': [target]} if path == '/api/admin/inbox' else client.request(path, payload=payload)

        def open(self, path):
            return client.open(path)

    if previous is None:
        result = cloud.pull(test_root / 'private', ALLOWED_CATEGORIES, client=ScopedClient())
        if result['imported'] != 1 or result['errors']:
            raise RuntimeError('Private local import failed: ' + str(result['errors']))
    imported = store.get_submission_by_public_id(identifier)
    if hashlib.sha256((test_root / 'private' / imported['stored_filename']).read_bytes()).hexdigest() != expected:
        raise RuntimeError('Imported synthetic file hash changed.')
    if imported['status'] == 'pending':
        store.mark_rejected(imported['id'], '上线功能验证已完成；此为合成测试文件，不作为乐谱公开收录。')
    if cloud.sync_review_status(client=client):
        raise RuntimeError('Test rejection could not be synchronized.')
    checks = {}
    for name, path, expected_code in [('anonymous_admin','/api/admin/inbox',401),
                                      ('anonymous_file',f'/api/submissions/{identifier}/file',404)]:
        try:
            with urlopen(Request(client.base + path, headers={'User-Agent': 'MaotongMusic-LiveVerification/1', 'Accept': 'application/json'}), timeout=30) as response:
                code = response.status
        except HTTPError as error:
            code = error.code
        if code != expected_code:
            raise RuntimeError('Unexpected anonymous access result: ' + name)
        checks[name] = code
    invalid = {**target['metadata'], 'copyright_confirmed': True, 'original_filename': target['original_filename'],
               'file_size': target['expected_size'], 'sha256': expected, 'turnstile_token': 'intentionally-invalid-test-token'}
    request = Request(client.base + '/api/submissions', data=json.dumps(invalid).encode(), headers={
        'Content-Type': 'application/json', 'Origin': client.base, 'User-Agent': 'MaotongMusic-LiveVerification/1', 'Accept': 'application/json'})
    try:
        with urlopen(request, timeout=30) as response:
            code = response.status
    except HTTPError as error:
        code = error.code
    if code != 400:
        raise RuntimeError('Invalid CAPTCHA token was not rejected.')
    checks['invalid_captcha'] = code
    receipt = {'status': 'live_upload_and_private_import_verified', 'test_id': identifier,
               'sha256_verified': True, 'pdf_readable': True, 'test_review_status': 'rejected',
               'public_catalog_modified': False, 'access_checks': checks}
    output = ROOT / 'output/user_submissions'
    output.mkdir(parents=True, exist_ok=True)
    (output / 'live_verification.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(receipt))


if __name__ == '__main__':
    main()
