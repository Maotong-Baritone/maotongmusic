"""Apply a bounded bilingual-title manifest locally; never contact storage or Git."""
from __future__ import annotations

import argparse
import copy
from contextlib import closing
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import uuid
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from submission_store import sync_catalog


def plan_updates(catalog: list[dict], manifest: dict) -> tuple[list[dict], list[dict]]:
    if manifest.get('scope') != 'local_catalog_update':
        raise ValueError('此清单仅供对照，不能用于目录更新')
    updated = copy.deepcopy(catalog)
    by_id = {row['public_id']: row for row in updated}
    if len(by_id) != len(updated):
        raise ValueError('目录标识重复，停止修改')
    changed, seen, language_corrections, description_corrections = [], set(), set(), set()
    voice_corrections, category_corrections = set(), set()
    detail_corrections = {field: set() for field in ('tonality', 'voice_count')}
    for proposal in manifest['proposals']:
        if proposal['translation_status'] not in {'reference', 'legacy', 'provisional'}:
            raise ValueError('不可采纳待核译名')
        for member in proposal['members']:
            uid = member['public_id']
            if uid in seen or uid not in by_id:
                raise ValueError(f'目标标识不存在或重复：{uid}')
            seen.add(uid)
            row = by_id[uid]
            if row['composer'] != proposal['composer'] or row['filename'] != member['source_file']:
                raise ValueError(f'作品身份或文件已变化：{uid}')
            source_language = member.get('source_language', member['language'])
            if row['language'] not in {source_language, member['language']}:
                raise ValueError(f'语言已变化，请重新审核：{uid}')
            if source_language != member['language']:
                if not member.get('language_note', '').strip() or not source_language or not member['language']:
                    raise ValueError(f'原唱语言更正缺少审核依据：{uid}')
                language_corrections.add(uid)
            if row['title'] not in {member['source_title'], member['proposed_title']}:
                raise ValueError(f'标题已被另行修改：{uid}')
            target_work = member.get('proposed_work', member['source_work'])
            if row['work'] not in {member['source_work'], target_work}:
                raise ValueError(f'所属作品已被另行修改：{uid}')
            if 'proposed_description' in member:
                source_description = member['source_description']
                target_description = member['proposed_description']
                if not target_description.strip() or row.get('description') not in {source_description, target_description}:
                    raise ValueError(f'谱本简介缺失或已被另行修改：{uid}')
                description_corrections.add(uid)
            if 'proposed_voice_types' in member:
                source_voices = member['voice_types']
                target_voices = member['proposed_voice_types']
                if not isinstance(target_voices, str) or not target_voices.strip() or not member.get('voice_note', '').strip():
                    raise ValueError(f'声部更正缺少有效声部或审核依据：{uid}')
                if row.get('voice_types') not in (source_voices, target_voices):
                    raise ValueError(f'声部已被另行修改：{uid}')
                voice_corrections.add(uid)
            for field, label in (('tonality', '调性'), ('voice_count', '演唱人数')):
                if f'proposed_{field}' not in member:
                    continue
                source_value = member.get(f'source_{field}')
                target_value = member[f'proposed_{field}']
                if source_value is None or not isinstance(target_value, str) or not target_value.strip() or not member.get(f'{field}_note', '').strip():
                    raise ValueError(f'{label}更正缺少原值、有效目标值或审核依据：{uid}')
                if row.get(field) not in (source_value, target_value):
                    raise ValueError(f'{label}已被另行修改：{uid}')
                detail_corrections[field].add(uid)
            if 'source_category' in member:
                source_category = member['source_category']
                target_category = proposal['category']
                if not source_category or not target_category or not member.get('category_note', '').strip():
                    raise ValueError(f'分类更正缺少审核依据：{uid}')
                if row.get('category') not in {source_category, target_category}:
                    raise ValueError(f'分类已被另行修改：{uid}')
                if source_category != target_category:
                    category_corrections.add(uid)
            metadata = {
                'schema_version': 1,
                'source_title': member['source_title'],
                'source_work': member['source_work'],
                'original_title': proposal['original_title'],
                'title_zh': proposal['title_zh'],
                'aliases_zh': proposal.get('aliases_zh', []),
                'catalog_number': proposal['catalog_number'],
                'version_label': member['version_label'],
                'translation_status': proposal['translation_status'],
                'translation_sources': [manifest['sources'][key] for key in proposal['translation_sources']],
                'notes': proposal['notes'],
                'review_status': proposal.get('review_status', 'curated'),
                'batch_id': manifest['batch_id'],
            }
            if proposal.get('aliases_original'):
                metadata['aliases_original'] = proposal['aliases_original']
            original = copy.deepcopy(row)
            row.update(title=member['proposed_title'], work=target_work, bilingual_title=metadata)
            if uid in description_corrections:
                row['description'] = target_description
            if uid in language_corrections:
                row['language'] = member['language']
                metadata['source_language'] = source_language
                metadata['language_note'] = member['language_note']
            if uid in voice_corrections:
                row['voice_types'] = target_voices
                metadata['source_voice_types'] = source_voices
                metadata['voice_note'] = member['voice_note']
            for field, ids in detail_corrections.items():
                if uid in ids:
                    row[field] = member[f'proposed_{field}']
                    metadata[f'source_{field}'] = member[f'source_{field}']
                    metadata[f'{field}_note'] = member[f'{field}_note']
            if uid in category_corrections:
                row['category'] = target_category
                metadata['source_category'] = source_category
                metadata['category_note'] = member['category_note']
            if row != original:
                changed.append({'public_id': uid, 'before': original, 'after': copy.deepcopy(row)})
    if len(seen) != manifest['record_count'] or len(manifest['proposals']) != manifest['work_count']:
        raise ValueError('清单数量不一致')
    for correction in manifest.get('work_corrections', []):
        uid = correction['public_id']
        if uid in seen or uid not in by_id:
            raise ValueError(f'更正目标不存在或重复：{uid}')
        seen.add(uid)
        row = by_id[uid]
        if any(row.get(key) != correction[key] for key in ('title', 'composer', 'filename', 'language')):
            raise ValueError(f'更正目标身份已变化：{uid}')
        if row['work'] not in {correction['source_work'], correction['proposed_work']}:
            raise ValueError(f'所属作品已被另行修改：{uid}')
        original = copy.deepcopy(row)
        row['work'] = correction['proposed_work']
        if row != original:
            changed.append({'public_id': uid, 'before': original, 'after': copy.deepcopy(row)})
    for change in changed:
        different = {key for key in change['before'].keys() | change['after'].keys()
                     if change['before'].get(key) != change['after'].get(key)}
        allowed = {'title', 'work', 'bilingual_title'}
        if change['public_id'] in language_corrections:
            allowed.add('language')
        if change['public_id'] in description_corrections:
            allowed.add('description')
        if change['public_id'] in voice_corrections:
            allowed.add('voice_types')
        if change['public_id'] in category_corrections:
            allowed.add('category')
        allowed.update(field for field, ids in detail_corrections.items() if change['public_id'] in ids)
        if not different <= allowed:
            raise ValueError('修改超出标题范围')
    return updated, changed


def atomic_bytes(path: Path, content: bytes) -> None:
    temporary = path.with_name(f'.{path.name}.{uuid.uuid4().hex}.tmp')
    try:
        with temporary.open('xb') as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def encoded(value) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=4) + '\n').encode('utf-8')


def apply_local(root: Path, manifest: dict) -> dict:
    root = root.resolve()
    data_path, logs_path = root / 'data.json', root / 'logs.json'
    previous_data, previous_logs = data_path.read_bytes(), logs_path.read_bytes()
    catalog, logs = json.loads(previous_data), json.loads(previous_logs)
    updated, changes = plan_updates(catalog, manifest)
    if not changes:
        return {'changed': 0, 'status': 'already_applied', 'remote_writes': False}
    stamp = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    backup = root / 'backup' / 'bilingual_titles' / stamp
    backup.mkdir(parents=True)
    (backup / 'data.before.json').write_bytes(previous_data)
    (backup / 'logs.before.json').write_bytes(previous_logs)
    database = root / 'submissions.db'
    if not database.is_file():
        raise ValueError('本地数据库不存在，停止修改')
    with closing(sqlite3.connect(database)) as source, closing(sqlite3.connect(backup / 'submissions.before.db')) as target:
        source.backup(target)
    if data_path.read_bytes() != previous_data or logs_path.read_bytes() != previous_logs:
        raise ValueError('目录或动态发生并发修改，停止覆盖')
    title_changes = sum(change['after'].get('bilingual_title', {}).get('batch_id') == manifest['batch_id'] for change in changes)
    correction_changes = len(changes) - title_changes
    message = f"整理 {manifest['work_count']} 个声乐作品的中外双语标题，涉及 {title_changes} 份乐谱；保留原文、作品号和版本，暂译单列标记。" if title_changes else ''
    if correction_changes:
        message += f"{' 另' if message else ''}修正 {correction_changes} 份谱件的所属作品关联。"
    language_changes = sum(change['after']['language'] != change['before']['language'] for change in changes)
    if language_changes:
        message += f" 另核正 {language_changes} 份附译词谱件的原唱语言。"
    category_changes = sum(change['after']['category'] != change['before']['category'] for change in changes)
    if category_changes:
        message += f" 按谱件实际收录范围订正 {category_changes} 份乐谱的分类。"
    for field, label in (('tonality', '调性'), ('voice_count', '演唱人数')):
        count = sum(change['after'].get(field) != change['before'].get(field) for change in changes)
        if count:
            message += f" 按谱面核正 {count} 份乐谱的{label}说明。"
    new_logs = [{'date': dt.datetime.now(ZoneInfo('America/Denver')).strftime('%Y-%m-%d %H:%M'),
                 'type': 'update',
                 'msg': message,
                 'batch_id': manifest['batch_id']}] + logs
    try:
        atomic_bytes(data_path, encoded(updated))
        atomic_bytes(logs_path, encoded(new_logs))
        sync_catalog(updated, database)
    except Exception:
        atomic_bytes(data_path, previous_data)
        atomic_bytes(logs_path, previous_logs)
        sync_catalog(catalog, database)
        raise
    receipt = {'batch_id': manifest['batch_id'], 'status': 'applied_locally', 'remote_writes': False,
               'work_count': manifest['work_count'], 'changed': len(changes),
               'title_record_count': title_changes, 'work_correction_count': correction_changes,
               'language_correction_count': language_changes,
               'catalog_count': len(updated), 'backup': str(backup),
               'before_sha256': hashlib.sha256(previous_data).hexdigest(),
               'after_sha256': hashlib.sha256(data_path.read_bytes()).hexdigest(),
               'changes': changes}
    (backup / 'receipt.json').write_bytes(encoded(receipt))
    return receipt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding='utf-8'))
    if args.execute:
        receipt = apply_local(ROOT, manifest)
        if receipt['status'] == 'applied_locally':
            (args.manifest.parent / 'application.json').write_bytes(encoded(receipt))
        print(json.dumps({key: value for key, value in receipt.items() if key != 'changes'}, ensure_ascii=False))
    else:
        _, changes = plan_updates(json.loads((ROOT / 'data.json').read_text(encoding='utf-8')), manifest)
        print(json.dumps({'works': manifest['work_count'], 'records': manifest['record_count'], 'would_change': len(changes), 'execute': False}, ensure_ascii=False))


if __name__ == '__main__':
    main()
