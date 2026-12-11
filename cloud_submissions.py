"""Pull authenticated private cloud submissions into the existing local review queue.

This module never writes the public catalog or the public R2 bucket. Acknowledge
only after the PDF and its SQLite record are durable; failed acknowledgements and
review updates remain in the local outbox for the next sync.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

import submission_store as store

PUBLIC_URL = 'https://upload.maotong.me'
UPLOAD_MAX_BYTES = 95 * 1024 * 1024


class CloudSubmissionError(RuntimeError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, newurl):
        return None


def configuration():
    base = os.environ.get('SUBMISSION_CLOUD_URL', '').rstrip('/')
    token = os.environ.get('SUBMISSION_CLOUD_ADMIN_TOKEN', '')
    if not base or len(token) < 32:
        raise CloudSubmissionError('尚未配置云端投稿连接，请按 README_用户投稿.md 完成配置。')
    url = urlsplit(base)
    if url.scheme != 'https' and not (url.scheme == 'http' and url.hostname in {'127.0.0.1', 'localhost'}):
        raise CloudSubmissionError('云端投稿服务必须使用 HTTPS')
    if url.username or url.password or url.query or url.fragment or url.path not in ('', '/'):
        raise CloudSubmissionError('云端投稿地址须为服务的 HTTPS 根地址')
    return base, token


def enabled():
    try:
        configuration()
        return True
    except CloudSubmissionError:
        return False


class CloudClient:
    def __init__(self):
        self.base, self.token = configuration()
        self.opener = build_opener(NoRedirect())

    def open(self, path, *, payload=None):
        headers = {'Authorization': 'Bearer ' + self.token, 'User-Agent': 'MaotongMusic-LocalReview/1', 'Accept': 'application/json'}
        data = None
        if payload is not None:
            data = json.dumps(payload, ensure_ascii=False).encode('utf-8')
            headers['Content-Type'] = 'application/json'
        request = Request(self.base + path, data=data, headers=headers)
        try:
            return self.opener.open(request, timeout=60)
        except HTTPError as error:
            if error.code == 401:
                raise CloudSubmissionError('云端投稿授权失败，请检查本机管理员连接密钥。') from None
            raise CloudSubmissionError(f'云端投稿服务返回 HTTP {error.code}，本地资料已保留，可重试。') from None
        except (URLError, TimeoutError, OSError) as error:
            reason = getattr(error, 'reason', error)
            if isinstance(reason, PermissionError) or getattr(reason, 'winerror', None) == 10013:
                raise CloudSubmissionError(
                    '后台进程的网络访问被运行环境拒绝。请关闭后台后，直接双击项目里的“启动管理工具.bat”重新启动。'
                ) from None
            raise CloudSubmissionError('暂时无法连接云端投稿服务，请检查网络后重试。') from None

    def request(self, path, *, payload=None):
        with self.open(path, payload=payload) as response:
            content = response.read(512 * 1024 + 1)
        if len(content) > 512 * 1024:
            raise CloudSubmissionError('云端返回资料过大，已停止接收。')
        try:
            value = json.loads(content)
            if not isinstance(value, dict):
                raise ValueError
            return value
        except (ValueError, UnicodeError):
            raise CloudSubmissionError('云端返回格式无效，未修改公开资料。') from None


def sync_review_status(*, client=None):
    if not enabled() and client is None:
        return []
    errors = []
    client = client or CloudClient()
    for row in store.cloud_sync_queue():
        try:
            path = '/api/admin/submissions/' + str(uuid.UUID(row['cloud_id']))
            if not row['acknowledged']:
                client.request(path + '/ack', payload={})
                store.update_cloud_link(row['submission_id'], acknowledged=True)
            client.request(path + '/review', payload={'status': row['status'], 'review_note': row['review_note']})
            store.update_cloud_link(row['submission_id'], status=row['status'], note=row['review_note'])
        except (CloudSubmissionError, ValueError) as error:
            message = f"投稿 #{row['submission_id']}：{error}"
            store.update_cloud_link(row['submission_id'], error=str(error))
            errors.append(message)
    return errors


def _values(row, categories):
    try:
        identifier = str(uuid.UUID(row['id']))
        if identifier != row['id'] or uuid.UUID(identifier).version != 4:
            raise ValueError
        size = int(row['expected_size'])
        digest = row['sha256']
        if not 16 <= size <= UPLOAD_MAX_BYTES or not re.fullmatch('[a-f0-9]{64}', digest):
            raise ValueError
        meta = row['metadata']
        values = {'public_id': identifier, 'status': 'pending', 'copyright_confirmed': 1,
                  'stored_filename': identifier + '.pdf', 'sha256': digest, 'file_size': size,
                  'submitted_at': row['uploaded_at'], 'lyrics_original': '', 'lyrics_translation': ''}
        for key, limit in [('title',200),('composer',200),('work',200),('language',100),('category',100),
                           ('sub_category',120),('voice_count',100),('voice_types',150),('tonality',80),
                           ('description',2000),('submitter_name',100),('submitter_email',254)]:
            value = meta.get(key, '')
            if not isinstance(value, str) or len(value) > limit:
                raise ValueError
            values[key] = value.strip()
        if not all(values[k] for k in ('title','composer','submitter_name','submitter_email')):
            raise ValueError
        if values['category'] not in categories or meta.get('copyright_confirmed') != 1:
            raise ValueError
        source = meta.get('source', '')
        if not isinstance(source, str) or not 1 <= len(source) <= 1000:
            raise ValueError
        values['description'] = ('来源／版本：' + source + '\n\n' + values['description']).strip()
        name = re.split(r'[\\/]', row['original_filename'])[-1]
        values['original_filename'] = ''.join(c for c in name if c.isprintable())[:255] or 'score.pdf'
        return values
    except (ValueError, KeyError, TypeError, AttributeError):
        raise CloudSubmissionError('云端投稿资料校验失败，未导入。') from None


def _download(client, values, directory):
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / values['stored_filename']
    temp = directory / (values['public_id'] + '.download-' + uuid.uuid4().hex + '.part')
    if target.exists():
        raise CloudSubmissionError('私有目录中存在未关联的同名文件，请先检查。')
    digest = hashlib.sha256()
    size = 0
    try:
        with client.open('/api/admin/submissions/' + values['public_id'] + '/file') as response, temp.open('xb') as output:
            while chunk := response.read(1024 * 1024):
                size += len(chunk)
                if size > values['file_size']:
                    raise CloudSubmissionError('收到的文件超过声明大小，已停止下载。')
                digest.update(chunk)
                output.write(chunk)
            output.flush()
            os.fsync(output.fileno())
        if size != values['file_size'] or digest.hexdigest() != values['sha256']:
            raise CloudSubmissionError('PDF 大小或 SHA-256 校验不符，未导入。')
        import pymupdf as fitz
        try:
            with fitz.open(temp) as document:
                if not document.is_pdf or document.needs_pass or document.page_count < 1:
                    raise ValueError
                if document.embfile_count():
                    raise ValueError
        except Exception:
            raise CloudSubmissionError('PDF 无法读取、已加密或包含附件，请联系投稿人提供普通 PDF。') from None
        temp.replace(target)
        return target
    finally:
        temp.unlink(missing_ok=True)


def pull(directory, categories, *, client=None, catalog_hashes=()):
    client = client or CloudClient()
    inbox = client.request('/api/admin/inbox').get('submissions')
    if not isinstance(inbox, list) or len(inbox) > 20:
        raise CloudSubmissionError('云端投稿列表格式无效。')
    result = {'imported': 0, 'existing': 0, 'duplicates': 0, 'errors': []}
    known_hashes = set(catalog_hashes)
    for row in inbox:
        target = None
        try:
            values = _values(row, categories)
            existing = store.get_submission_by_public_id(values['public_id'])
            if existing:
                if not store.get_cloud_link(existing['id']):
                    raise CloudSubmissionError('同一编号已用于本地投稿，请核对来源。')
                result['existing'] += 1
                continue
            duplicate = store.find_active_duplicate(values['sha256'])
            if duplicate or values['sha256'] in known_hashes:
                client.request('/api/admin/submissions/' + values['public_id'] + '/review', payload={
                    'status': 'rejected', 'review_note': '已收到相同内容的 PDF，或本库已收录该文件，暂不重复收录。'})
                result['duplicates'] += 1
                continue
            target = _download(client, values, directory)
            store.create_submission(values, cloud_id=values['public_id'])
            target = None  # The database now owns this durable private PDF.
            result['imported'] += 1
        except (CloudSubmissionError, OSError) as error:
            result['errors'].append(str(error))
        finally:
            if target is not None:
                target.unlink(missing_ok=True)
    result['errors'].extend(sync_review_status(client=client))
    return result
