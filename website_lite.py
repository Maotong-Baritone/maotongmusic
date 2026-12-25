"""Split the public catalog into small immutable files, so phones do not download every description.

The complete release stays the source of truth. These files repeat it in pieces: a page first reads the
list rows, then the searchable notes, and reads a score's own details only when that score is opened.
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
import uuid

VERSION = 1
PREFIX = 'website/lite'
LIST_FIELDS = ('id', 'title', 'composer', 'work', 'language', 'category', 'sub_category', 'date',
               'voice_count', 'voice_types', 'tonality', 'has_lyrics', 'submitter_name')
TITLE_FIELDS = ('original_title', 'title_zh', 'catalog_number', 'version_label', 'translation_status',
                'aliases_original', 'aliases_zh')
DETAIL_ROWS = 100
# Provenance sentences repeat on thousands of scores and are not something people search for.
BOILERPLATE = re.compile(r'(PDF ?共|来源|原始链接|使用与署名|再分发|扫描来源|整套|合集|源扫描|谱面未改|由整册|由本站|'
                         r'作品页|SC/WWV|\(批量上传\)|用户提供)')


def encoded(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode('utf-8')


def search_text(description):
    text = re.sub(r'https?://\S+', '', description or '')
    parts = (part.strip() for part in re.split(r'[\n\r。；]+', text))
    return '；'.join(part for part in parts if part and not BOILERPLATE.match(part))


def list_row(row):
    result = {key: row[key] for key in LIST_FIELDS if row.get(key) not in ('', None, False)}
    result['p'] = base64.urlsafe_b64encode(uuid.UUID(row['public_id']).bytes).decode('ascii').rstrip('=')
    if row.get('storage_key') and row['storage_key'] != f"scores/{row['public_id'][:2]}/{row['public_id']}.pdf":
        result['storage_key'] = row['storage_key']
    if not str(row.get('filename', '')).lower().endswith('.pdf'):
        result['filename'] = row.get('filename', '')
    title = row.get('bilingual_title')
    if title:
        result['bilingual_title'] = {key: title[key] for key in TITLE_FIELDS if title.get(key)}
        if title.get('source_title') not in ('', None, row['title'], title.get('original_title')):
            result['bilingual_title']['source_title'] = title['source_title']
    return result


def detail_row(row):
    result = {}
    if row.get('description'):
        result['description'] = row['description']
    if row.get('bilingual_title'):
        result['bilingual_title'] = row['bilingual_title']
    return result


def chunks(rows):
    """Cut after scores chosen by their own id, so adding or removing scores leaves other pieces unchanged."""
    current = []
    for row in rows:
        current.append(row)
        chosen = int(hashlib.sha256(row['public_id'].encode()).hexdigest()[:8], 16) % 500 == 0
        if (len(current) >= 500 and chosen) or len(current) >= 2000:
            yield current
            current = []
    if current:
        yield current


def build(bundle):
    """Return the pointer entry and every file it needs, keyed by content digest."""
    files = {}

    def add(value):
        content = encoded(value)
        name = hashlib.sha256(content).hexdigest()
        files[f'{PREFIX}/{name}.json'] = content
        return name

    pieces = []
    for rows in chunks(bundle['scores']):
        details = [add([detail_row(row) for row in rows[start:start + DETAIL_ROWS]])
                   for start in range(0, len(rows), DETAIL_ROWS)]
        text = add([search_text(row.get('description')) for row in rows])
        pieces.append(dict(h=add(dict(rows=[list_row(row) for row in rows], text=text, details=details)),
                           n=len(rows)))
    entry = dict(version=VERSION, scores=pieces,
                 **{name: add(bundle[name]) for name in ('logs', 'literature', 'lyrics')})
    return entry, files
