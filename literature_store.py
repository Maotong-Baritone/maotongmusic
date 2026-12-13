"""Local literature administration; immutable PDFs and reversible catalog changes."""
from __future__ import annotations

import ast
import copy
import hashlib
import gc
import json
import os
import re
import time
import threading
import unicodedata
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

import pymupdf
import score_storage
from tools.sync_object_storage import ManifestEntry, S3Target
from tools.validate_literature import validate
from website_sync import public_origin

PDF_LOCK = threading.RLock()


class LiteratureError(ValueError):
    """An actionable failure that leaves the active bibliography intact."""


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')


def atomic_bytes(path, content):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name('.' + path.name + '.' + uuid.uuid4().hex + '.tmp')
    try:
        with temporary.open('xb') as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def identifier(value):
    try:
        canonical = str(uuid.UUID(str(value)))
        if canonical != value:
            raise ValueError
        return canonical
    except (ValueError, TypeError, AttributeError) as error:
        raise LiteratureError('文献或上传批次标识无效。') from error


def text(value, label, maximum=500, required=False):
    value = str(value or '').strip()
    if required and not value:
        raise LiteratureError('请填写' + label + '。')
    if len(value) > maximum:
        raise LiteratureError(f'{label}不能超过{maximum}个字符。')
    return value


def tokens(value, label):
    value = text(value, label, 2000)
    return list(dict.fromkeys(v.strip() for v in re.split(r'[、,，;；\n]+', value) if v.strip()))


def name_key(value):
    decomposed = unicodedata.normalize('NFKD', unicodedata.normalize('NFKC', str(value)))
    return ''.join(c for c in decomposed.casefold().replace('ß', 'ss') if c.isalnum())


def person_id(name):
    first = unicodedata.normalize('NFKD', name.split('/')[0]).casefold().replace('ß', 'ss')
    first = ''.join(c for c in first if not unicodedata.combining(c))
    return re.sub(r'[^\w]+', '-', first).strip('-') or 'person-' + uuid.uuid4().hex


def fingerprint(document):
    return hashlib.sha256(encoded(document)).hexdigest()


def inspect_pdf(path):
    try:
        with PDF_LOCK, pymupdf.open(path) as document:
            if not document.is_pdf or document.needs_pass or not document.page_count:
                raise LiteratureError('PDF为空、不是有效文档或需要打开密码。')
            metadata = document.metadata or {}
            searchable = any(document[p].get_text().strip() for p in range(min(3, document.page_count)))
            contents = []
            for _, title, page in document.get_toc()[:30]:
                if 1 <= page <= document.page_count:
                    contents.append(dict(title=str(title)[:250], pdf_page=page))
            return dict(page_count=document.page_count,
                        embedded_title=str(metadata.get('title', ''))[:500],
                        embedded_author=str(metadata.get('author', ''))[:500],
                        text_status='前几页有可检索文字' if searchable else '前几页以图像为主（未做OCR）',
                        contents=contents)
    except LiteratureError:
        raise
    except Exception as error:
        raise LiteratureError('无法读取PDF，请检查文件是否完整、是否需要打开密码。') from error


def cover_bytes(path, page):
    try:
        with PDF_LOCK, pymupdf.open(path) as document:
            if document.needs_pass or not 1 <= page <= document.page_count:
                raise LiteratureError('封面页码超出PDF实际页数。')
            source = document[page - 1]
            scale = min(600 / max(source.rect.width, 1), 850 / max(source.rect.height, 1))
            pixmap = source.get_pixmap(matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csRGB, alpha=False)
            return pixmap.tobytes('jpeg', jpg_quality=85)
    except LiteratureError:
        raise
    except Exception as error:
        raise LiteratureError('PDF封面生成失败，请检查所选页是否能正常打开。') from error


def verify_public_pdf(origin, document):
    url = origin + '/' + document['storage_key']
    for attempt in range(4):
        try:
            digest, size = hashlib.sha256(), 0
            with urlopen(Request(url, headers={'User-Agent': 'Maotong-LiteratureAdmin/1.0'}), timeout=60) as response:
                if response.status != 200:
                    raise LiteratureError('公开下载尚未就绪。')
                for chunk in iter(lambda: response.read(1024 * 1024), b''):
                    size += len(chunk)
                    digest.update(chunk)
            if size != document['file_size'] or digest.hexdigest() != document['sha256']:
                raise LiteratureError('公开下载PDF的完整性校验失败。')
            return
        except (OSError, URLError, LiteratureError) as error:
            if isinstance(error, HTTPError) and error.code not in (404, 408, 429, 500, 502, 503, 504):
                raise LiteratureError('公开下载验证失败，尚未收录。') from error
            if attempt == 3:
                raise LiteratureError('公开下载验证未完成，文件已保留，请稍后重新保存。') from error
            time.sleep(2 ** attempt)


def publish_pdfs(root, pairs):
    entries = [ManifestEntry(d['id'], '', d['storage_key'], d['file_size'], d['sha256'], p) for d, p in pairs]
    try:
        target = S3Target(**vars(score_storage._configuration(force=True)))
        with ThreadPoolExecutor(max_workers=min(3, len(entries))) as pool:
            states = list(pool.map(target.inspect, entries))
        if any(state.status == 'different' for state in states):
            raise LiteratureError('R2已有同一标识但内容不同的文件，未覆盖，请核对后重试。')
        result = score_storage.publish_entries(entries, force=True, workers=3)
        if not result.enabled:
            raise LiteratureError('请先配置R2存储，再保存文献。')
        origin = public_origin(root)
        with ThreadPoolExecutor(max_workers=min(3, len(pairs))) as pool:
            list(pool.map(lambda pair: verify_public_pdf(origin, pair[0]), pairs))
    except LiteratureError:
        raise
    except Exception as error:
        raise LiteratureError('PDF上传或校验未完成，尚未写入书目；文件和填写的信息已保留，可重试。') from error


class LiteratureStore:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.private = self.root / 'private_uploads' / 'literature'
        self.catalog_path = self.root / 'literature.json'
        self.logs_path = self.root / 'logs.json'

    def read(self):
        try:
            data = json.loads(self.catalog_path.read_text(encoding='utf-8-sig'))
            if not isinstance(data, dict) or data.get('schema_version') != 1:
                raise ValueError
            for key in ('documents', 'subjects', 'document_types'):
                if not isinstance(data.get(key), list):
                    raise ValueError
            return data
        except (OSError, ValueError) as error:
            raise LiteratureError('文献目录无法读取，请检查literature.json；未创建或覆盖原目录。') from error

    def document(self, document_id):
        identifier(document_id)
        for document in self.read()['documents']:
            if document['id'] == document_id:
                return document
        raise LiteratureError('这份文献不存在，可能已移入回收站。')

    def batch_path(self, batch_id):
        return self.private / 'staging' / identifier(batch_id)

    def batch(self, batch_id):
        try:
            return json.loads((self.batch_path(batch_id) / 'batch.json').read_text(encoding='utf-8'))
        except (OSError, ValueError) as error:
            raise LiteratureError('找不到这批上传，请重新选择文件。') from error

    def save_batch(self, batch):
        atomic_bytes(self.batch_path(batch['id']) / 'batch.json', encoded(batch))

    def local_pdf(self, document_id):
        return self.private / 'files' / (identifier(document_id) + '.pdf')

    def trash_entries(self):
        active = {d['id'] for d in self.read()['documents']}
        entries = []
        for path in (self.private / 'trash').glob('*.json'):
            entry = json.loads(path.read_text(encoding='utf-8'))
            if not entry.get('restored_at') and entry['document']['id'] not in active:
                entries.append(entry)
        return sorted(entries, key=lambda e: e['deleted_at'], reverse=True)

    def people(self):
        """Use the frontend's explicit composer aliases, never shared surnames."""
        people, aliases, score_ids = {}, {}, set()
        def register(person, extra=(), preferred=False):
            pid = person['id']
            if preferred or pid not in people:
                people[pid] = dict(id=pid, name=person['name'])
            for label in [person['name'], *person['name'].split('/'), *extra]:
                aliases.setdefault(name_key(label), set()).add(pid)
        for document in self.read()['documents']:
            for person in document['authors'] + document['translators'] + document['related_composers']:
                register(person, preferred=True)
        groups = []
        non_people = {'ABRSM', '多位作曲家', '未署名（待核）', '佚名（民歌）'}
        source = self.root / 'js' / 'composer-index.js'
        if source.is_file():
            alias_source = source.read_text(encoding='utf-8')
            match = re.search(r'const COMPOSER_NAME_GROUPS = (\[.*?\n\s*\]);', alias_source, re.S)
            if match:
                groups = ast.literal_eval(match[1])
            match = re.search(r'const NON_PERSON_COMPOSERS = new Set\((\[.*?\])\);', alias_source, re.S)
            if match:
                non_people.update(ast.literal_eval(match[1]))
        canonical = {name_key(name): group for group in groups for name in group}
        score_path = self.root / 'data.json'
        scores = json.loads(score_path.read_text(encoding='utf-8-sig')) if score_path.is_file() else []
        for row in scores:
            for raw in str(row.get('composer', '')).split('、'):
                if not raw or raw in non_people or any(word in raw for word in ['佚名', '未署名', '多位作曲家', '集体创作']):
                    continue
                if raw == '姜夔 / 罗忠镕（配伴奏）':
                    raw = '姜夔'
                group = canonical.get(name_key(raw), [raw])
                person = dict(id=person_id(group[0]), name=re.sub(r'\s*/\s*', '/', group[0].strip()))
                register(person, [raw, *group])
                score_ids.add(person['id'])
        return people, aliases, score_ids

    def resolve_people(self, rows, default_role, registry):
        people, aliases, score_ids = registry
        result = []
        if len(rows) > 30:
            raise LiteratureError('每组人物最多填写30位。')
        for row in rows:
            name = text(row.get('name'), '姓名', 200)
            if not name:
                continue
            matches = aliases.get(name_key(name), set())
            if len(matches) > 1:
                raise LiteratureError('姓名有多个对应人物，请从提示列表中选择完整姓名：' + name)
            pid = next(iter(matches)) if matches else person_id(name)
            if pid in people:
                name = people[pid]['name']
            else:
                people[pid] = dict(id=pid, name=name)
                for alias in [name, *name.split('/')]:
                    aliases.setdefault(name_key(alias), set()).add(pid)
            person = dict(id=pid, name=name)
            if default_role:
                person['role'] = text(row.get('role'), '人物职责', 80) or default_role
            else:
                person['has_scores'] = pid in score_ids
            if person not in result:
                result.append(person)
        return result

    def duplicate_index(self):
        index = {d['sha256']:dict(kind='literature', title=d['title'], id=d['id']) for d in self.read()['documents']}
        for row in self.trash_entries():
            d = row['document']
            index.setdefault(d['sha256'], dict(kind='trash', title=d['title'], id=d['id']))
        manifest = self.root / 'storage-manifest.json'
        score_path = self.root / 'data.json'
        if manifest.is_file() and score_path.is_file():
            scores = {d['public_id']:d for d in json.loads(score_path.read_text(encoding='utf-8-sig'))}
            for row in json.loads(manifest.read_text(encoding='utf-8-sig'))['entries']:
                if row['public_id'] in scores:
                    d = scores[row['public_id']]
                    index.setdefault(row['sha256'], dict(kind='score', title=d['title'], id=d['id']))
        return index

    def stage(self, uploads, *, max_files=20, max_bytes=900*1024*1024, work_id=''):
        if not uploads or len(uploads) > max_files:
            raise LiteratureError(f'请一次选择1至{max_files}份PDF。')
        works = {d['work_id'] for d in self.read()['documents']}
        if work_id and work_id not in works:
            raise LiteratureError('关联的著作已不存在，请重新选择。')
        batch = dict(id=str(uuid.uuid4()), files=[], skipped=[], status='review', work_id=work_id)
        directory = self.batch_path(batch['id'])
        directory.mkdir(parents=True, exist_ok=False)
        duplicates, total = self.duplicate_index(), 0
        discarded = []
        for upload_index, upload in enumerate(uploads):
            name = re.split(r'[\\/]', upload.filename or '')[-1]
            name = text(''.join(c for c in name if c.isprintable()), '文件名', 255)
            source = directory / (uuid.uuid4().hex + '.pdf')
            try:
                if not name.lower().endswith('.pdf'):
                    raise LiteratureError('仅支持PDF文件。')
                digest, size = hashlib.sha256(), 0
                with source.open('xb') as output:
                    for chunk in iter(lambda: upload.stream.read(1024*1024), b''):
                        size += len(chunk); total += len(chunk)
                        if total > max_bytes:
                            raise LiteratureError(f'本批总大小不能超过{max_bytes//1024//1024} MB。')
                        digest.update(chunk); output.write(chunk)
                with source.open('rb') as handle:
                    if handle.read(5) != b'%PDF-':
                        raise LiteratureError('文件内容不是PDF。')
                sha = digest.hexdigest()
                if sha in duplicates:
                    batch['skipped'].append(dict(filename=name, reason='完全重复', existing=duplicates[sha]))
                    source.unlink()
                    continue
                info = inspect_pdf(source)
                did = str(uuid.uuid5(uuid.NAMESPACE_URL, 'maotongmusic:literature:sha256:' + sha))
                final = directory / (did + '.pdf')
                source.replace(final)
                atomic_bytes(directory / (did + '-1.jpg'), cover_bytes(final, 1))
                row = dict(id=did, filename=name, title=name[:-4].strip() or '未命名文献',
                           sha256=sha, file_size=size, **info)
                batch['files'].append(row)
                duplicates[sha] = dict(kind='batch', title=name, id=did)
            except LiteratureError as error:
                discarded.append(source)
                batch['skipped'].append(dict(filename=name, reason=str(error)))
                if total > max_bytes:
                    batch['skipped'].extend(dict(filename=re.split(r'[\\/]', f.filename or '')[-1], reason='本批大小已达上限，请另行上传。') for f in uploads[upload_index+1:])
                    break
        # A failed native PDF constructor can retain a Windows file handle in
        # its exception cycle. Release that cycle after leaving the handler.
        if discarded:
            gc.collect()
            for path in discarded:
                try:
                    path.unlink(missing_ok=True)
                except PermissionError:
                    pass  # Invalid input stays private and is never cataloged.
        self.save_batch(batch)
        return batch

    def preview_cover(self, batch_id, document_id, page=1):
        batch = self.batch(batch_id)
        row = next((r for r in batch['files'] if r['id'] == identifier(document_id)), None)
        if not row or not 1 <= page <= row['page_count']:
            raise LiteratureError('找不到所选PDF或封面页码无效。')
        directory = self.batch_path(batch_id)
        path = directory / f'{document_id}-{page}.jpg'
        if not path.exists():
            atomic_bytes(path, cover_bytes(directory / (document_id + '.pdf'), page))
        return path

    def metadata(self, fields, source, catalog, registry):
        result = dict(title=text(fields.get('title'), '书名或题名', 300, True),
                      original_title=text(fields.get('original_title'), '原题名', 500),
                      document_type=text(fields.get('document_type'), '文献类型', 80, True),
                      subjects=list(dict.fromkeys(fields.get('subjects', []))),
                      tags=tokens(fields.get('tags'), '细分标签'),
                      languages=tokens(fields.get('languages'), '正文语言'),
                      is_translation=bool(fields.get('is_translation')),
                      publisher=text(fields.get('publisher'), '出版社或机构', 500) or None,
                      edition=text(fields.get('edition'), '版本', 500) or '版本未核',
                      isbn=text(fields.get('isbn'), 'ISBN', 100),
                      purpose=text(fields.get('purpose'), '收录用途', 1000),
                      summary=text(fields.get('summary'), '内容简介', 8000),
                      notes=text(fields.get('notes'), '版本及文件说明', 8000),
                      text_status=text(fields.get('text_status'), '文本状况', 300) or source.get('text_status', '未核'))
        if result['document_type'] not in {v['id'] for v in catalog['document_types']}:
            raise LiteratureError('请选择有效的文献类型。')
        if not result['subjects'] or not set(result['subjects']) <= {v['id'] for v in catalog['subjects']}:
            raise LiteratureError('请至少选择一个有效的学科方向。')
        if not result['languages']:
            raise LiteratureError('请填写正文语言；不确定时可填“未核”。')
        year = text(fields.get('year'), '年份', 4)
        if year and (not year.isdecimal() or not 1000 <= int(year) <= 2100):
            raise LiteratureError('年份请填1000至2100之间的四位数字，不确定可留空。')
        result['year'] = int(year) if year else None
        result['authors'] = self.resolve_people(fields.get('authors', []), '作者', registry)
        if not result['authors']:
            result['authors'] = [dict(id='unattributed', name='未署名（待核）', role='作者')]
        result['translators'] = self.resolve_people(fields.get('translators', []), '译者', registry)
        result['related_composers'] = self.resolve_people(fields.get('related_composers', []), '', registry)
        result['contents'] = []
        if len(fields.get('contents', [])) > 100:
            raise LiteratureError('文件定位最多填写100条。')
        for item in fields.get('contents', []):
            title = text(item.get('title'), '目录条目', 250)
            page = str(item.get('pdf_page') or '').strip()
            if not title and not page:
                continue
            if not title or not page.isdecimal() or not 1 <= int(page) <= source['page_count']:
                raise LiteratureError('文件定位须填写标题和有效的PDF实际页码。')
            result['contents'].append(dict(title=title, pdf_page=int(page)))
        page = str(fields.get('cover_page') or source.get('cover_page', 1))
        if not page.isdecimal() or not 1 <= int(page) <= source['page_count']:
            raise LiteratureError('封面页码须在PDF实际页数范围内。')
        result['cover_page'] = int(page)
        return result

    def _commit(self, catalog, message, action, *, before, extra=None):
        """Back up and roll back the bibliography, log and affected small files."""
        originals = {self.catalog_path:before, self.logs_path:self.logs_path.read_bytes()}
        if self.catalog_path.read_bytes() != before:
            raise LiteratureError('书目已被其他操作更新，请刷新页面后重试。')
        logs = json.loads(originals[self.logs_path].decode('utf-8-sig'))
        now = datetime.now(timezone.utc).astimezone(ZoneInfo('America/Denver'))
        log = dict(date=now.strftime('%Y-%m-%d %H:%M'), type=action, msg=message, library='literature')
        changes = dict(extra or {})
        changes[self.catalog_path] = encoded(catalog)
        changes[self.logs_path] = encoded([log] + logs)
        for path in changes:
            if not path.resolve().is_relative_to(self.root):
                raise LiteratureError('文件路径超出文献目录。')
            originals.setdefault(path, path.read_bytes() if path.exists() else None)
        backup = self.root/'backup/literature_admin'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
        backup.mkdir(parents=True, exist_ok=False)
        for path, content in originals.items():
            if content is not None:
                target = backup / path.relative_to(self.root)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
        written = []
        try:
            for path, content in changes.items():
                if (path.read_bytes() if path.exists() else None) != originals[path]:
                    raise LiteratureError('资料在保存期间有变化，已停止覆盖，请重试。')
                if path == self.catalog_path:
                    errors = validate(catalog, self.root)
                    if errors:
                        raise LiteratureError('书目检查未通过：' + '；'.join(errors[:3]))
                atomic_bytes(path, content)
                written.append(path)
        except Exception:
            for path in reversed(written):
                if path.read_bytes() != changes[path]:
                    raise LiteratureError('并发修改影响了恢复，请从文献备份核对。')
                if originals[path] is None:
                    path.unlink()
                else:
                    atomic_bytes(path, originals[path])
            raise

    def publish(self, batch_id, forms, *, publisher=None):
        batch = self.batch(batch_id)
        if batch['status'] == 'published':
            return batch['published_ids']
        batch['drafts'] = forms
        self.save_batch(batch)
        before = self.catalog_path.read_bytes()
        catalog = self.read()
        registry = self.people()
        selected = [row for row in batch['files'] if forms.get(row['id'], {}).get('include')]
        if not selected:
            raise LiteratureError('请至少勾选一份要收录的文献。')
        duplicate = self.duplicate_index()
        works = {d['work_id'] for d in catalog['documents']}
        groups = {}
        for row in selected:
            reference = forms[row['id']].get('work_id', 'new')
            if reference not in works | {'new'} and reference not in {'draft/' + r['id'] for r in selected}:
                raise LiteratureError('关联的著作无效或未勾选收录。')
            groups[row['id']] = reference
        def work_id(did, chain=()):
            if did in chain:
                raise LiteratureError('版本关联形成了循环，请将其中一份选择为“新著作”。')
            reference = groups[did]
            if reference == 'new':
                return 'work-' + did
            if reference.startswith('draft/'):
                return work_id(reference[6:], (*chain, did))
            return reference
        documents, pairs, covers = [], [], {}
        for row in selected:
            if row['sha256'] in duplicate:
                raise LiteratureError('这份PDF已被收录或在回收站中：' + row['title'])
            path = self.batch_path(batch_id) / (row['id'] + '.pdf')
            if not path.is_file() or path.stat().st_size != row['file_size'] or score_storage.file_sha256(path) != row['sha256']:
                raise LiteratureError('暂存PDF已变化或丢失，请重新上传。')
            document = self.metadata(forms[row['id']], row, catalog, registry)
            document.update(id=row['id'], work_id=work_id(row['id']), page_count=row['page_count'],
                            file_size=row['file_size'], sha256=row['sha256'],
                            storage_key=f'literature/{row["id"][:2]}/{row["id"]}.pdf',
                            cover=f'img/literature/{row["id"]}.jpg', source='用户上传的PDF文件',
                            added_at=datetime.now(timezone.utc).astimezone(ZoneInfo('America/Denver')).date().isoformat())
            covers[self.root/document['cover']] = self.preview_cover(batch_id, row['id'], document['cover_page']).read_bytes()
            documents.append(document); pairs.append((document, path))
        (publisher or publish_pdfs)(self.root, pairs)
        if self.catalog_path.read_bytes() != before:
            raise LiteratureError('上传期间书目已变化；PDF与填写信息已保留，请重新保存。')
        for document, path in pairs:
            target = self.local_pdf(document['id'])
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                if score_storage.file_sha256(target) != document['sha256']:
                    raise LiteratureError('本地文献副本冲突，未覆盖。')
            else:
                # This is a private local copy; it never enters the website build.
                import shutil
                temporary = target.with_suffix('.part')
                shutil.copyfile(path, temporary)
                os.replace(temporary, target)
        candidate = copy.deepcopy(catalog)
        candidate['documents'] = documents + candidate['documents']
        completed = dict(batch, status='published', published_ids=[d['id'] for d in documents])
        covers[self.batch_path(batch_id)/'batch.json'] = encoded(completed)
        self._commit(candidate, f'音乐文献新增{len(documents)}份：' + '、'.join(d['title'] for d in documents), 'add', before=before, extra=covers)
        return completed['published_ids']

    def edit(self, document_id, fields, token):
        before = self.catalog_path.read_bytes(); catalog = self.read()
        original = next((d for d in catalog['documents'] if d['id'] == identifier(document_id)), None)
        if not original or fingerprint(original) != token:
            raise LiteratureError('这份文献已被修改或移除，请刷新后再编辑。')
        updated = dict(original, **self.metadata(fields, original, catalog, self.people()))
        work = fields.get('work_id') or original['work_id']
        if work == 'new':
            work = 'work-' + document_id
        elif work not in {d['work_id'] for d in catalog['documents']}:
            raise LiteratureError('关联的著作已不存在，请刷新后选择。')
        updated['work_id'] = work
        extra = {}
        if updated['cover_page'] != original.get('cover_page', 1):
            if not self.local_pdf(document_id).is_file():
                raise LiteratureError('这份旧收录没有本地PDF副本，请保持现有封面。')
            extra[self.root/updated['cover']] = cover_bytes(self.local_pdf(document_id), updated['cover_page'])
        catalog['documents'] = [updated if d['id'] == document_id else d for d in catalog['documents']]
        self._commit(catalog, '音乐文献修改：' + updated['title'], 'edit', before=before, extra=extra)
        return updated

    def delete(self, document_id, token):
        before = self.catalog_path.read_bytes(); catalog = self.read()
        document = self.document(document_id)
        if fingerprint(document) != token:
            raise LiteratureError('这份文献已被修改，请刷新后重试。')
        entry = dict(document=document, deleted_at=datetime.now(timezone.utc).isoformat(), restored_at=None)
        catalog['documents'] = [d for d in catalog['documents'] if d['id'] != document_id]
        self._commit(catalog, '音乐文献移入回收站：' + document['title'], 'delete', before=before,
                     extra={self.private/'trash'/(document_id+'.json'):encoded(entry)})

    def restore(self, document_id, *, verifier=None):
        document_id = identifier(document_id)
        before = self.catalog_path.read_bytes(); catalog = self.read()
        path = self.private/'trash'/(document_id+'.json')
        try:
            entry = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError) as error:
            raise LiteratureError('回收站中没有这份文献。') from error
        document = entry['document']
        if entry.get('restored_at') or any(d['id'] == document_id or d['sha256'] == document['sha256'] for d in catalog['documents']):
            raise LiteratureError('这份文献已经恢复或存在完全相同的PDF。')
        (verifier or verify_public_pdf)(public_origin(self.root), document)
        entry['restored_at'] = datetime.now(timezone.utc).isoformat()
        catalog['documents'].insert(0, document)
        self._commit(catalog, '音乐文献恢复：' + document['title'], 'restore', before=before,
                     extra={path:encoded(entry)})
