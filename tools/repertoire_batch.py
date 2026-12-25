"""Tag vocal repertoire works in small batches.

    export  Pick catalog scores, group them into works and versions, and write
            batch.json plus ai_input.md (the only file a tagging session reads).
    sheet   Turn the session's suggestions.json into review.csv and new_tags.csv.
    import  Apply the reviewed sheets. Dry run by default; --out writes a copy,
            --write appends to repertoire/data. Every score link is checked with
            the site's own RepertoireCore before anything is written.

See imports/repertoire_tags/README.md for the workflow.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import json
import re
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / 'repertoire' / 'data'
CATALOG = ROOT / 'data.json'
DATA_FILES = {'works': 'works', 'versions': 'versions', 'composers': 'composers', 'tags': 'tags'}

YES = {'y', 'yes', '是', '好', '确认', 'ok', '✓', '√', '1'}
NO = {'n', 'no', '否', '不', '不要', 'x', '×', '0'}
LANG_CODES = {
    '德语': 'de', '意大利语': 'it', '法语': 'fr', '英语': 'en', '俄语': 'ru', '西班牙语': 'es', '拉丁语': 'la',
    '汉语': 'zh', '捷克语': 'cs', '波兰语': 'pl', '葡萄牙语': 'pt', '加泰罗尼亚语': 'ca', '匈牙利语': 'hu',
    '挪威语': 'no', '瑞典语': 'sv', '丹麦语': 'da', '芬兰语': 'fi', '荷兰语': 'nl', '日语': 'ja', '希伯来语': 'he',
    '韩语': 'ko',
}
VOICES = {'高声部': 'high', '中声部': 'medium', '低声部': 'low', '女高音': 'soprano', '女中音': 'mezzo-soprano',
          '女低音': 'contralto', '男高音': 'tenor', '男中音': 'baritone', '男低音': 'bass'}
VOICE_ORDER = list(VOICES.values())
PERIODS = {'renaissance', 'early-baroque', 'baroque', 'classical', 'romantic', 'late-romantic', '20th-early', '20th-late',
           'contemporary'}  # the ids RepertoireCore labels
GENRES = {'艺术歌曲': 'art-song', '声乐套曲': 'song-cycle', '乐谱书/曲集': 'song-collection'}
COLLECTIONS = {'声乐套曲', '乐谱书/曲集'}
SOLO = {'艺术歌曲'} | COLLECTIONS  # the categories a batch takes scores from
SET_GENRES = {'song-cycle', 'song-collection'}
# Marnat numbers for Ravel need their dot (「M. 50」, 「M. A 9」), so a stray 「M 5」 is not taken for one.
CATALOG_RE = re.compile(r'\b(?:(?:Op|KV?|D|BWV|Hob|WoO)\.?\s*|M\.\s*(?:A\s*)?)\d+[a-z]?(?:\s*No\.?\s*\d+)?\b', re.I)
TITLE_CATALOG_RE = re.compile(r',\s*(?:(?:Op|K|KV|D)\.?\s*|M\.\s*(?:A\s*)?)\d.*$', re.I)
CJK_RE = re.compile(r'[\u4e00-\u9fff]')
LATIN_RE = re.compile(r'[A-Za-z\u00c0-\u024f]')
EDITION_WORDS = r'版|调|声部|整套|整册|钢琴|独唱|合唱|选|册|总谱|缩编|附'
CONTENTS_RES = (re.compile(r'^\s*(\d+)\s*[.、]\s*(\S.*?)\s*$'), re.compile(r'^\s*(\S.*?)\s+no\.?\s*(\d+)\s*$', re.I))
KEY_RE = re.compile(r'^(降|升)?([A-Ga-g][#b♯♭]?)(大|小)?调$')
SPLIT_RE = re.compile(r'[、,，;；/\s]+')
REVIEW_FIELDS = ['确认', '编号', '序号', '原题', '中文题', '谱件', '建议核心标签', '建议次要标签', '依据',
                 '改后核心标签', '改后次要标签', '备注']
NEW_TAG_FIELDS = ['确认', '中文名', '英文名', '分类', '别名', '定义', '分组', '百科条目', '用到的作品数', 'AI建议', 'id']


class BatchError(Exception):
    pass


# ---------- small helpers ----------

def route_key(name: str) -> str:
    """Same slug as RepertoireCore.routeKey and js/composer-index.js."""
    text = unicodedata.normalize('NFD', name or '')
    text = ''.join(ch for ch in text if not unicodedata.combining(ch)).lower().replace('ß', 'ss')
    return re.sub(r'[\W_]+', '-', text).strip('-')


def slug(text: str) -> str:
    return route_key(text).replace('-', '')[:32] or 'work'


def norm_catalog(text: str | None) -> str | None:
    if not text:
        return None
    text = re.sub(r'(?i)\b(op|no)\.?\s*(?=\d)', lambda m: m.group(1).capitalize() + '. ', text)
    text = re.sub(r'\bM\.\s*(?=(?:A\s*)?\d)', 'M. ', text)
    return re.sub(r'\s+', ' ', text).strip()


def read_json(path: Path):
    return json.loads(path.read_text(encoding='utf-8'))


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='\n') as fh:  # the repo's JSON uses LF, also on Windows
        fh.write(text)


def write_json(path: Path, value) -> None:
    write_text(path, json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def read_csv(path: Path) -> list[dict]:
    raw = path.read_bytes()
    for encoding in ('utf-8-sig', 'gb18030'):  # Excel on Chinese Windows may save as GBK
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise BatchError(f'{path.name} 编码无法识别，请另存为 UTF-8 CSV')
    return [{k.strip(): (v or '').strip() for k, v in row.items() if k} for row in csv.DictReader(io.StringIO(text))]


def write_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    with path.open('w', encoding='utf-8-sig', newline='') as fh:  # BOM so Excel opens it as UTF-8
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def answer(value: str) -> bool | None:
    value = (value or '').strip().lower()
    if value in YES:
        return True
    if value in NO:
        return False
    return None


def names(cell: str) -> list[str]:
    return [n for n in SPLIT_RE.split(cell or '') if n]


def load_data(data_dir: Path) -> dict:
    return {key: read_json(data_dir / f'{name}.json') for key, name in DATA_FILES.items()}


def linked_ids(data: dict) -> set[str]:
    ids = set()
    for w in data['works']['works']:
        ids.update(s['public_id'] for s in w.get('scores') or [])
    for v in data['versions']['versions']:
        ids.update(s['public_id'] for s in v.get('scores') or [])
    return ids


# ---------- export ----------

def split_title(title: str) -> tuple[str, str]:
    """「Original/中文」 -> (head, tail). Legacy rows written 「孔雀/Le Paon」 are turned round."""
    head, sep, tail = (title or '').partition('/')
    if sep and CJK_RE.search(head) and not LATIN_RE.search(head) and LATIN_RE.search(tail) and not CJK_RE.search(tail):
        head, tail = tail, head
    return head, tail


def plain_title(head: str) -> str:
    """The title before an edition note or catalogue number: 「Histoires naturelles, M. 50」 -> 「Histoires naturelles」."""
    return TITLE_CATALOG_RE.sub('', re.split(r'[（(]', head)[0]).strip()


def track_title(text: str) -> tuple[str, str | None]:
    """A track-list line 「Le Paon / 孔雀」 -> ('Le Paon', '孔雀'); one without a Chinese half stays whole."""
    head, sep, tail = text.partition('/')
    if sep and CJK_RE.search(tail) and not CJK_RE.search(head) and head.strip():
        return head.strip(), tail.strip()
    return text.strip(), None


def parse_row(row: dict) -> dict:
    bt = row.get('bilingual_title') or {}
    title = row.get('title') or ''
    head, tail = split_title(title)
    original = bt.get('original_title') or plain_title(head)
    zh = bt.get('title_zh')
    if not zh and re.search(r'[\u4e00-\u9fff]', tail):
        zh = re.split(r'[（(,，]', tail)[0].strip() or None
    if not zh and not tail:
        # Legacy rows write 「Songs of Travel（旅行之歌）」; an edition note such as （高声部版） is not a title.
        m = re.search(r'[（(]([^（()）]+)[)）]', head)
        if m and re.search(r'[\u4e00-\u9fff]', m.group(1)) and not re.search(EDITION_WORDS, m.group(1)):
            zh = m.group(1).strip()
    status = bt.get('translation_status')
    match = CATALOG_RE.search(title)
    tonality = (row.get('tonality') or '').strip()
    parts = [p for p in (row.get('voice_types') or '').split('、') if p]
    voice = parts[0] if parts and parts[0] in VOICES else None
    m = KEY_RE.match(tonality)
    # Spaced like the rest of the site, 「降 E 调」: 「降E大调」 -> 「降 E 大调」, 「d小调」 -> 「d 小调」.
    key = ' '.join(x for x in (m.group(1), m.group(2), (m.group(3) or '') + '调') if x) if m else None
    label = [voice + '版'] if voice else []
    label += [key or tonality] if (key or tonality) else []
    label += ['独唱与钢琴'] if '钢琴' in parts else []
    return {
        'public_id': row['public_id'], 'category': row.get('category') or '', 'original': original, 'zh': zh,
        'zh_status': status if status in ('legacy', 'sourced', 'provisional') else ('legacy' if zh else None),
        'aliases': list(bt.get('aliases_zh') or []),
        'catalog': norm_catalog(bt.get('catalog_number') or (match.group(0) if match else None)),
        'voice': VOICES.get(voice), 'key': key, 'tonality': tonality, 'label': ' · '.join(label) or '谱件',
        'language': LANG_CODES.get((row.get('language') or '').strip()),
        'description': row.get('description') or '', 'title': title, 'work': (row.get('work') or '').strip(),
    }


def contents(description: str) -> list[tuple[int, str]]:
    """A complete set's own track list, one song a line: 「1. Love Sight」 or 「Infant Joy no.1」."""
    found = []
    for line in (description or '').splitlines():
        m = CONTENTS_RES[0].match(line)
        if m:
            found.append((int(m.group(1)), m.group(2)))
            continue
        m = CONTENTS_RES[1].match(line)
        if m:
            found.append((int(m.group(2)), m.group(1)))
    numbers = [n for n, _ in found]
    return found if len(found) >= 2 and len(set(numbers)) == len(numbers) else []


def nests(catalog: str | None, set_catalog: str | None) -> bool:
    """D. 957 No. 4 sits in D. 957. A set filed under more than one number, 「D. 957、D. 965A」, also holds the
    song whose whole number is one of them (D. 965A)."""
    parts = [c.strip() for c in (set_catalog or '').split('、') if c.strip()]
    return bool(catalog) and (any(catalog.startswith(c + ' No.') for c in parts) or (len(parts) > 1 and catalog in parts))


def title_key(text: str | None) -> str:
    return route_key(text or '').replace('-', '')


def text_author(rows: list[dict]) -> dict | None:
    for r in rows:
        # The Chinese name runs to the end of its line (「A. E. 豪斯曼」 keeps its spaces) or to a track list on the same line.
        m = re.search(r'诗人：\s*([^/\n]+?)\s*/\s*([^\n；;，,]+?)(?=\s+\d+[.、]|\s*(?:$|[\r\n；;，,]))', r['description'])
        if m:
            return {'name': m.group(1).strip(), 'name_zh': m.group(2).strip()}
    for r in rows:
        m = re.match(r'\s*(?!歌词)([\u4e00-\u9fff·]+?)词', r['description'])  # 「歌词首句为…」 names nobody
        if m:
            return {'name_zh': m.group(1)}
    return None


def export(args) -> Path:
    batch_dir = Path(args.batch)
    if (batch_dir / 'batch.json').exists() and not args.force:
        raise BatchError(f'{batch_dir} 已有 batch.json；如要重建请加 --force')
    data = load_data(Path(args.data_dir))
    rows = read_json(Path(args.catalog))
    taken = linked_ids(data)
    pattern = re.compile(args.match, re.I)
    wanted = route_key(args.composer)
    picked, skipped, not_solo = [], [], []
    for row in rows:
        people = [route_key(p.split('/')[0]) for p in (row.get('composer') or '').split('、')]
        if wanted not in people or not pattern.search(f"{row.get('title', '')} {row.get('work') or ''}"):
            continue
        if (row.get('category') or '') not in SOLO:
            # A choral arrangement of a cycle is another work's score: it is listed, never taken for the set.
            not_solo.append(row)
            continue
        (skipped if row['public_id'] in taken else picked).append(row)
    if not picked:
        raise BatchError('没有选中任何未关联的谱件，请检查 --composer 和 --match')
    credits = {r.get('composer') for r in picked}
    if len(credits) != 1:
        raise BatchError('一批只处理一位作曲家，选中了：' + '；'.join(sorted(credits)))
    credit = credits.pop()
    name, _, name_zh = credit.partition('/')
    existing = next((c for c in data['composers']['composers'] if route_key(c['name']) == route_key(name)), None)
    composer = ({'status': 'existing', 'id': existing['id'], 'name': existing['name']} if existing else
                {'status': 'new', 'name': name.strip(), 'name_zh': name_zh.strip() or None, 'route_key': route_key(name)})

    parsed = [parse_row(r) for r in picked]
    catalogs = {p['catalog'] for p in parsed if p['catalog']}
    def is_collection(p):
        return p['category'] in COLLECTIONS or (p['catalog'] and 'No.' not in p['catalog']
                                                and any(' No.' in c and nests(c, p['catalog']) for c in catalogs))
    parents: dict[str, dict] = {}
    for p in [p for p in parsed if is_collection(p)]:
        key = slug(p['catalog'] or p['original'])
        work = parents.setdefault(key, {'key': key, 'parent_key': None, 'sequence': None, 'rows': [], 'catalog': p['catalog'],
                                        'genre': None})
        work['rows'].append(p)
        # A set is a cycle or a collection by whichever of its scores the library files as one; an
        # 「艺术歌曲」 complete-set row says nothing about the set itself.
        if work['genre'] is None and p['category'] in COLLECTIONS:
            work['genre'] = GENRES[p['category']]
    for work in parents.values():
        work['genre'] = work['genre'] or 'song-collection'
    # A set the library holds no score of still heads its songs when every one of them nests in it by number
    # (Op. 42 No. 1 in Op. 42) and names it, with that number, in 「work」. It links no score, since none holds it.
    nested: dict[str, list] = {}
    for p in parsed:
        if is_collection(p) or not p['catalog'] or ' No.' not in p['catalog']:
            continue
        base = p['catalog'].split(' No.')[0]
        if not any(nests(p['catalog'], w['catalog']) for w in parents.values()):
            nested.setdefault(base, []).append(p)
    scoreless = []
    for base, songs in nested.items():
        named = {p['work'] for p in songs}
        if len(named) != 1 or len({p['catalog'] for p in songs}) < 2:
            continue
        head = parse_row({'public_id': None, 'title': named.pop()})
        if head['catalog'] != base:
            continue
        key = slug(base)
        parents[key] = {'key': key, 'parent_key': None, 'sequence': None, 'rows': [], 'catalog': base,
                        'genre': 'song-collection', 'named': head, 'song_rows': songs}
        scoreless.append(f"{head['original']}（{base}）")
    by_title = {title_key((w['rows'][0] if w['rows'] else w['named'])['original']): w for w in parents.values()}
    listed = {r['public_id']: {title_key(track_title(t)[0]) for _, t in contents(r['description'])}
              for w in parents.values() for r in w['rows']}

    def parent_for(p):
        """(parent, by_number): Op. 48 No. 7 sits in Op. 48; a row without numbers names its set in 「work」."""
        by_number = next((w for w in parents.values() if nests(p['catalog'], w['catalog'])), None)
        if by_number:
            return by_number, True
        return (by_title.get(title_key(plain_title(split_title(p['work'])[0]))) if p['work'] else None), False

    # Two settings may share a title (Wandrers Nachtlied is D. 224 and D. 768): their own numbers keep them apart.
    settings: dict[str, set] = {}
    for p in parsed:
        if not is_collection(p) and p['catalog']:
            settings.setdefault(slug(p['original']), set()).add(slug(p['catalog']))
    children: dict[str, dict] = {}
    for p in [p for p in parsed if not is_collection(p)]:
        key = slug(p['catalog']) if p['catalog'] and 'No.' in p['catalog'] else slug(p['original'])
        if p['catalog'] and 'No.' not in p['catalog'] and len(settings[key]) > 1:
            key += slug(p['catalog'])
        work = children.setdefault(key, {'key': key, 'rows': [], 'catalog': p['catalog'], 'genre': GENRES.get(p['category'], 'art-song')})
        work['rows'].append(p)
        parent, by_number = parent_for(p)
        work['parent_key'], work['by_number'] = (parent['key'] if parent else None), by_number
        # Its place is its number, or failing one the place its title states: 「D. 965A（《天鹅之歌》第14首）」.
        seq = re.search(r'No\. (\d+)', p['catalog'] or '') or (re.search(r'[（(][^（）()]*第(\d+)首', p['title']) if parent else None)
        work['sequence'] = int(seq.group(1)) if seq else None

    # A set is split by its own track list, never by matching titles elsewhere. A set whose songs hang in it by
    # number (Op. 48 No. 7) keeps to its numbers. A single that names its set in 「work」 takes its place in the
    # set's list, and must be on it.
    track_lists = {}
    for w in parents.values():
        mine = [c for c in children.values() if c['parent_key'] == w['key']]
        if any(c['by_number'] for c in mine):
            continue
        songs: dict[str, dict] = {}
        for r in w['rows']:
            for number, line in contents(r['description']):
                title, zh = track_title(line)
                song = songs.setdefault(title_key(title), {'sequence': number, 'title': title, 'zh': zh, 'ids': []})
                if song['sequence'] != number:
                    raise BatchError(f"{w['key']} 的两份整套谱曲序不一致：{title}")
                song['ids'].append(r['public_id'])
        if not songs:
            continue
        for c in mine:
            song = songs.get(title_key(c['rows'][0]['original']))
            if song is None:
                raise BatchError(f"单曲 {c['rows'][0]['title']} 注明属于 {w['key']}，但不在这套谱自带的曲目表里，请核对")
            c['sequence'], song['single'] = song['sequence'], c['key']
        track_lists[w['key']] = sorted(songs.values(), key=lambda song: song['sequence'])

    def per_set(values, flag, parse, songs=False) -> dict:
        """「值」 covers the whole batch; 「套曲名=值」 one set and its songs; 「Op. 43 No. 1=值」 one song, where allowed."""
        out = {}
        for value in values or []:
            scope, eq, item = value.rpartition('=')
            target = '*'
            if eq:
                number = norm_catalog(scope.strip()) if songs and ' No.' in scope else None
                found = by_title.get(title_key(scope)) or next(
                    (c for c in children.values() if number and c['catalog'] == number), None)
                if not found:
                    raise BatchError(f"{flag} 写的{'单曲' if number else '套曲'}「{scope.strip()}」不在本批")
                target = found['key']
            if target in out:
                raise BatchError(f'{flag} 对「{scope.strip() or "整批"}」写了两次')
            out[target] = parse(item)
        return out

    def parse_poet(text):
        """「原名 / 中文名」, with an optional role in （） and further people after 「 + 」; 「佚名（民歌）」 for a traditional text."""
        people = []
        for person in text.split(' + '):
            person, role = re.fullmatch(r'\s*(.*?)\s*(?:（([^（）]+)）)?\s*', person, re.S).groups()
            name, sep, name_zh = person.partition('/')
            if person == '佚名':
                entry = {'name_zh': '佚名', 'anonymous': True}
            elif sep and name.strip() and name_zh.strip():
                entry = {'name': name.strip(), 'name_zh': name_zh.strip()}
            else:
                raise BatchError('--poet 请写成「原名 / 中文名」或「套曲名=原名 / 中文名」，如 "Wilhelm Müller / 威廉·米勒"')
            people.append({**entry, 'role': role} if role else entry)
        return people

    def parse_period(period):
        if period.strip() not in PERIODS:
            raise BatchError(f'--period「{period.strip()}」不是已有的时期 id：' + '、'.join(sorted(PERIODS)))
        return period.strip()

    def parse_genre(genre):
        if genre.strip() not in SET_GENRES:
            raise BatchError(f'--genre「{genre.strip()}」只能是 ' + ' 或 '.join(sorted(SET_GENRES)))
        return genre.strip()

    poets = per_set(args.poet, '--poet', parse_poet, songs=True)
    periods = per_set(args.period, '--period', parse_period)
    genres = per_set(getattr(args, 'genre', None), '--genre', parse_genre)

    def check_poet(key, author, people):
        """The catalogue may name fewer people than the reviewer, never someone else."""
        same = author is None or any(author['name'] == p.get('name') if author.get('name') else
                                     author.get('name_zh', '') in p['name_zh'] for p in people)
        if not same:
            raise BatchError(f"{key} 的著录写的诗人是 {author.get('name') or author.get('name_zh')}，"
                             f"与 --poet 不一致；请分批导出或去掉 --poet")

    set_authors: dict[str, dict] = {}
    works = []
    for work in list(parents.values()) + sorted(children.values(), key=lambda w: (w['parent_key'] or '', w['sequence'] or 0, w['key'])):
        rows_ = work.pop('rows')
        named, song_rows = work.pop('named', None), work.pop('song_rows', None)
        best = next((r for r in rows_ if r['zh_status']), rows_[0]) if rows_ else named
        author = text_author(rows_)
        if song_rows:
            # A set with no score of its own names its poet only where all of its songs name the same one.
            said = [text_author([r]) for r in song_rows]
            author = said[0] if said[0] and all(a == said[0] for a in said) else None
        set_key = work['key'] if work['key'] in parents else work.get('parent_key')
        poet = poets.get(work['key']) or poets.get(set_key) or poets.get('*')
        if poet:
            # A poet given on the command line is the reviewer's statement for that song, that set or the batch.
            check_poet(work['key'], author, poet)
        elif work.get('parent_key') is None:
            if author:
                set_authors[work['key']] = author
        else:
            inherited = set_authors.get(work['parent_key'])
            if inherited and (author is None or ('name' not in author and author.get('name_zh')
                                                 and author['name_zh'] in inherited.get('name_zh', ''))):
                author = inherited  # the cycle names its poet once; songs say only 「海涅词」 or nothing
        languages = sorted({r['language'] for r in rows_ or song_rows or [] if r['language']})
        genre = work['genre']
        stated = (genres.get(work['key']) or genres.get('*')) if work['key'] in parents else None
        if stated:
            # The reviewer settles a set's genre only where no score of it says; the catalogue's word stands.
            filed = next((GENRES[r['category']] for r in rows_ if r['category'] in COLLECTIONS), None)
            if filed and filed != stated:
                raise BatchError(f"{work['key']} 的整套谱著录为 {filed}，与 --genre {stated} 不一致")
            genre = stated
        entry = {
            'key': work['key'], 'parent_key': work.get('parent_key'), 'sequence': work.get('sequence'),
            'title_original': best['original'], 'title_zh': best['zh'], 'title_zh_status': best['zh_status'],
            'aliases': sorted({a for r in rows_ for a in r['aliases']}), 'catalog_number': work['catalog'],
            'genre': genre, 'period': periods.get(set_key) or periods.get('*'), 'languages': languages,
            'text_authors': [dict(p) for p in poet] if poet else [author] if author else [], 'scores': [], 'versions': [],
        }
        if not entry['parent_key'] and best['work'] and work['key'] not in parents:
            entry['collection_title'] = best['work']  # its set is not in this batch; keep the catalogue's name for it
        if work['key'] in parents:
            # The site already prints each score's own key or edition label next to the link.
            entry['scores'] = [{'public_id': r['public_id'], 'role': 'complete'} for r in rows_]
        else:
            versions: dict[str, dict] = {}
            for r in rows_:
                v = versions.setdefault(r['label'], {'label': r['label'], 'key': r['key'], 'voices': [r['voice']] if r['voice'] else [], 'scores': []})
                v['scores'].append({'public_id': r['public_id'], 'role': 'standalone'})
            entry['versions'] = sorted(versions.values(), key=lambda v: (VOICE_ORDER.index(v['voices'][0]) if v['voices'] else 99, v['label']))
            if entry['parent_key']:
                # Contained only where the numbers nest or the set's own track list names the song.
                entry['scores'] = [{'public_id': s['public_id'], 'role': 'contained'} for s in next(
                    w for w in works if w['key'] == entry['parent_key'])['scores']
                    if work['by_number'] or title_key(entry['title_original']) in listed.get(s['public_id'], ())]
        works.append(entry)

    used = {w['key'] for w in works}
    for parent_key, songs in track_lists.items():
        parent = next(w for w in works if w['key'] == parent_key)
        for song in songs:
            if song.get('single'):
                # The single keeps its own scores and titles; it only moves into its place in the list.
                entry = next(w for w in works if w['key'] == song['single'])
                works.remove(entry)
                works.append(entry)
                continue
            key = slug(song['title'])
            if key in used:
                key = slug(parent_key + song['title'])
            used.add(key)
            works.append({
                'key': key, 'parent_key': parent_key, 'sequence': song['sequence'],
                'title_original': song['title'], 'title_zh': song['zh'], 'title_zh_status': 'legacy' if song['zh'] else None,
                'aliases': [],
                'catalog_number': None, 'genre': 'art-song', 'period': parent['period'], 'languages': parent['languages'],
                'text_authors': parent['text_authors'], 'versions': [],
                'scores': [{'public_id': pid, 'role': 'contained'} for pid in song['ids']],
            })

    # Songs already in the repertoire stay as they are; they are only hung under their new set.
    by_score = {}
    for w in data['works']['works']:
        for link in w.get('scores') or []:
            by_score[link['public_id']] = w
    owners = {w['id']: w for w in data['works']['works']}
    for v in data['versions']['versions']:
        for link in v.get('scores') or []:
            by_score[link['public_id']] = owners[v['work_id']]
    attach = []
    for r in skipped:
        p = parse_row(r)
        existing = by_score.get(r['public_id'])
        parent = None if is_collection(p) else parent_for(p)[0]
        if parent and existing and not existing.get('parent_id') and existing['id'] not in {a['id'] for a in attach}:
            attach.append({'id': existing['id'], 'title_original': existing['title_original'], 'parent_key': parent['key']})

    batch = {'batch_id': batch_dir.name, 'created': dt.date.today().isoformat(),
             'selection': {'composer': args.composer, 'match': args.match, 'period': args.period,
                           **({'poet': args.poet} if args.poet else {}),
                           **({'genre': args.genre} if getattr(args, 'genre', None) else {})},
             'composer': composer, 'skipped_already_linked': [r['public_id'] for r in skipped],
             **({'skipped_not_solo': [{'public_id': r['public_id'], 'title': r.get('title'), 'category': r.get('category')}
                                      for r in not_solo]} if not_solo else {}),
             'works': works,
             **({'attach': attach} if attach else {})}
    write_json(batch_dir / 'batch.json', batch)
    write_text(batch_dir / 'ai_input.md', ai_input(batch, data['tags']))
    scores = sum(len([s for s in w['scores'] if s['role'] != 'contained']) + sum(len(v['scores']) for v in w['versions']) for w in works)
    print(f'导出 {len(works)} 首作品、{scores} 份谱到 {batch_dir}；已关联而跳过 {len(skipped)} 份。')
    for r in not_solo:
        print(f"不是独唱谱，没有收入：{r.get('title')}（{r.get('category')}）")
    for s in scoreless:
        print(f'乐谱库没有 {s} 的整套谱：按单曲的作品号和作品出处建立上级作品，不关联谱件')
    for a in attach:
        print(f"已有作品 {a['id']}（{a['title_original']}）将挂到 {a['parent_key']} 之下")
    return batch_dir


def ai_input(batch: dict, tags: dict) -> str:
    cats = {c['id']: c['name_zh'] for c in tags['categories']}
    lines = [
        f"# 标签候选：{batch['batch_id']}",
        '',
        '请只读本文件，输出同目录的 suggestions.json，不要读其他文件。',
        '',
        '1. 只按你对原诗内容有把握的部分给标签；不熟悉的作品整条留空，不要猜。',
        '2. 每首 1–3 个核心标签、0–3 个次要标签，用下方标签表的中文名。',
        '3. 整批共用的作曲家风格标签只写一次，放在 batch.secondary，会加到每一首；单首里不要重复。套曲或曲集本身只标贯穿整体的主题。',
        '4. 标签表缺少、且本批至少两首用得上的概念，可写入 new_tags，最多 8 个；只在一首里出现的不要新增。',
        '5. 每首写一句依据，40 字以内，说明诗里哪里体现这些标签；引用原诗不超过半行。',
        '6. 新的风格标签填 "group_id": "styles"；reading_id（音乐百科条目 id）不确定就留 null，审核时再补。',
        '',
        '```json',
        '{"batch": {"core": [], "secondary": ["风格标签"]},',
        ' "works": {"作品编号": {"core": ["中文标签"], "secondary": [], "reason": "依据"}},',
        ' "new_tags": [{"id": "tag-英文短名", "name_zh": "", "name_en": "", "category": "分类 id", "aliases": [],',
        '               "definition": "一句话定义", "group_id": null, "reading_id": null, "recommend": true}]}',
        '```',
        '',
        '## 标签分类',
        '',
        '、'.join(f"{c['id']}（{c['name_zh']}）" for c in tags['categories']),
        '',
        '## 现有标签',
        '',
    ]
    for t in tags['tags']:
        group = '，风格' if t.get('group_id') else ''
        lines.append(f"- {t['name_zh']}（{cats.get(t['category'], t['category'])}{group}）：{t['definition']}")
    lines += ['', '## 本批作品', '', '| 编号 | 所属 | 序号 | 原题 | 中文题 | 诗人 |', '|---|---|---|---|---|---|']
    for w in batch['works']:
        poet = '、'.join(a.get('name') or a.get('name_zh') for a in w['text_authors']) or '—'
        lines.append(f"| {w['key']} | {w['parent_key'] or '—'} | {w['sequence'] or '—'} | {w['title_original']} | {w['title_zh'] or '—'} | {poet} |")
    return '\n'.join(lines) + '\n'


# ---------- sheet ----------

def tag_lookup(tags: list[dict]) -> dict[str, dict]:
    table = {}
    for t in tags:
        for n in [t['id'], t['name_zh'], t['name_en'], *(t.get('aliases') or [])]:
            table[n.strip().lower()] = t
    return table


def sheet(args) -> None:
    batch_dir = Path(args.batch)
    batch = read_json(batch_dir / 'batch.json')
    data = load_data(Path(args.data_dir))
    suggestions = read_json(batch_dir / 'suggestions.json')
    if (batch_dir / 'review.csv').exists() and not args.force:
        raise BatchError('review.csv 已存在，可能已有人工修改；如要重建请加 --force')
    new_tags = suggestions.get('new_tags') or []
    known = tag_lookup(data['tags']['tags'] + new_tags)
    by_key = suggestions.get('works') or {}
    shared = suggestions.get('batch') or {}
    unknown = sorted({n for s in [*by_key.values(), shared] for n in [*s.get('core', []), *s.get('secondary', [])]
                      if n.strip().lower() not in known})
    if unknown:
        raise BatchError('suggestions.json 用了标签表和 new_tags 里都没有的标签：' + '、'.join(unknown))
    if set(by_key) - {w['key'] for w in batch['works']}:
        raise BatchError('suggestions.json 有不在本批的作品编号：' + '、'.join(sorted(set(by_key) - {w['key'] for w in batch['works']})))
    show = lambda items: '、'.join(known[n.strip().lower()]['name_zh'] for n in items)
    rows, usage = [], {}
    credits = {c['route_key']: c['name'] for c in batch.get('composers') or []}
    for w in batch['works']:
        s = dict(by_key.get(w['key']) or {})
        if s:  # shared style tags go on every work the session tagged, never on one it left blank
            s['core'] = [*s.get('core', []), *[n for n in shared.get('core', []) if n not in s.get('core', [])]]
            s['secondary'] = [*s.get('secondary', []), *[n for n in shared.get('secondary', [])
                                                         if n not in s['core'] and n not in s.get('secondary', [])]]
        for n in [*s.get('core', []), *s.get('secondary', [])]:
            usage[known[n.strip().lower()]['name_zh']] = usage.get(known[n.strip().lower()]['name_zh'], 0) + 1
        count = len([x for x in w['scores'] if x['role'] != 'contained']) + sum(len(v['scores']) for v in w['versions'])
        within = len(w['scores']) - len([x for x in w['scores'] if x['role'] != 'contained'])
        rows.append({'确认': '', '编号': w['key'], '序号': w['sequence'] or '', '原题': w['title_original'],
                     '中文题': w['title_zh'] or '',
                     '谱件': f'{count} 份' if count else f'收在整套谱里（{within} 份）' if within else '乐谱库暂无整套谱',
                     '建议核心标签': show(s.get('core', [])),
                     '建议次要标签': show(s.get('secondary', [])), '依据': s.get('reason', ''),
                     '改后核心标签': '', '改后次要标签': '', '备注': credits.get(w.get('composer'), '')})
    write_csv(batch_dir / 'review.csv', REVIEW_FIELDS, rows)
    write_csv(batch_dir / 'new_tags.csv', NEW_TAG_FIELDS, [{
        '确认': '', '中文名': t['name_zh'], '英文名': t['name_en'], '分类': t['category'], '别名': '、'.join(t.get('aliases') or []),
        '定义': t['definition'], '分组': t.get('group_id') or '', '百科条目': t.get('reading_id') or '',
        '用到的作品数': usage.get(t['name_zh'], 0), 'AI建议': '推荐' if t.get('recommend', True) else '可选', 'id': t['id'],
    } for t in new_tags])
    print(f'生成审核表 {batch_dir / "review.csv"}（{len(rows)} 行）和新标签表（{len(new_tags)} 个）。')


# ---------- import ----------

def plan_import(batch_dir: Path, data: dict, assume_yes: bool) -> tuple[dict, list[str]]:
    """Return the merged data and notes. Raises BatchError on anything unsafe."""
    batch = read_json(batch_dir / 'batch.json')
    review = {r['编号']: r for r in read_csv(batch_dir / 'review.csv')}
    new_rows = read_csv(batch_dir / 'new_tags.csv') if (batch_dir / 'new_tags.csv').exists() else []
    notes = []
    data = json.loads(json.dumps(data))  # never touch the caller's copy
    tag_list = data['tags']['tags']
    existing_ids = {t['id'] for t in tag_list}
    rejected = set()
    for r in new_rows:
        ok = answer(r['确认'])
        if ok is None and assume_yes:
            ok = True
        if not ok:
            rejected.update(n.lower() for n in [r['中文名'], r['英文名'], r['id'], *names(r['别名'])] if n)
            continue
        if r['id'] in existing_ids:
            raise BatchError(f"新标签 id {r['id']} 已存在")
        tag = {'id': r['id'], 'category': r['分类'], 'name_zh': r['中文名'], 'name_en': r['英文名'], 'parent_id': None,
               'aliases': names(r['别名']), 'definition': r['定义']}
        if r['分组']:
            tag['group_id'] = r['分组']
        if r['百科条目']:
            tag['reading_id'] = r['百科条目']
        tag_list.append(tag)
        existing_ids.add(tag['id'])
        notes.append(f"新增标签：{tag['name_zh']}（{tag['id']}）")
    known = tag_lookup(tag_list)

    def resolve(cell: str, key: str) -> list[str]:
        out = []
        for n in names(cell):
            tag = known.get(n.lower())
            if tag:
                out.append(tag['id'])
            elif n.lower() in rejected:
                notes.append(f'{key}：新标签「{n}」未确认，已略去')
            else:
                raise BatchError(f'{key}：标签「{n}」不在标签表中')
        return out

    taken = linked_ids(data)
    chosen = []
    for w in batch['works']:
        r = review.get(w['key'])
        if r is None:
            raise BatchError(f"review.csv 缺少作品 {w['key']}")
        if r['改后核心标签'] or r['改后次要标签']:
            core, secondary = resolve(r['改后核心标签'], w['key']), resolve(r['改后次要标签'], w['key'])
        elif answer(r['确认']) or (assume_yes and answer(r['确认']) is None):
            core, secondary = resolve(r['建议核心标签'], w['key']), resolve(r['建议次要标签'], w['key'])
        else:
            continue
        chosen.append((w, core, secondary))
    keys = {w['key'] for w, _, _ in chosen}
    for w in batch['works']:  # a confirmed song needs its cycle, even if the cycle's own tags wait
        if w['key'] not in keys and any(c['parent_key'] == w['key'] for c, _, _ in chosen):
            chosen.insert(0, (w, [], []))
            keys.add(w['key'])
            notes.append(f"{w['key']}：所属套曲尚未确认标签，先建立作品、不加标签")
    if not chosen and (batch['works'] or not batch.get('add_versions')):  # a batch may only add scores to works already there
        raise BatchError('review.csv 里没有确认的作品')

    composers = data['composers']['composers']

    def composer_id_for(composer: dict) -> str:
        if composer['status'] == 'existing':
            return composer['id']
        match = next((c for c in composers if route_key(c['name']) == composer['route_key']), None)
        if match:
            return match['id']
        composer_id = f"composer-{max(int(c['id'].split('-')[1]) for c in composers) + 1:04d}"
        composers.append({'id': composer_id, 'name': composer['name'], **({'name_zh': composer['name_zh']} if composer.get('name_zh') else {}),
                          'route_key': composer['route_key'], 'birth_year': None, 'birth_year_source': None})
        notes.append(f"新增作曲家：{composer['name']}（{composer_id}），出生年份待补依据")
        return composer_id

    # A batch has one 「composer」, or a list 「composers」 whose route_key each work names in its own 「composer」.
    people = {c['route_key']: c for c in batch.get('composers') or []}
    composer_ids = {}
    for w, _, _ in chosen:
        credit = w.get('composer') if people else None
        if people and credit not in people:
            raise BatchError(f"{w['key']}：作曲家「{credit}」不在本批的 composers 里")
        if credit not in composer_ids:
            composer_ids[credit] = composer_id_for(people[credit] if people else batch['composer'])

    works, versions = data['works']['works'], data['versions']['versions']
    next_no = max(int(w['id'].split('-')[1]) for w in works) + 1
    ids = {}
    for w, _, _ in chosen:
        ids[w['key']] = f'rep-{next_no:04d}'
        next_no += 1
    for w, core, secondary in chosen:
        for link in w['scores'] + [s for v in w['versions'] for s in v['scores']]:
            if link['public_id'] in taken and link['role'] != 'contained':
                raise BatchError(f"{w['key']}：谱件 {link['public_id']} 已关联到其他作品")
        work_id = ids[w['key']]
        parent_id = ids.get(w['parent_key']) if w['parent_key'] else None
        if w.get('parent_id'):  # a song of a set the repertoire already has
            home = next((x for x in data['works']['works'] if x['id'] == w['parent_id']), None)
            if w['parent_key'] or home is None or home['composer_id'] != composer_ids[w.get('composer') if people else None]:
                raise BatchError(f"{w['key']}：所属作品 {w['parent_id']} 不存在、作曲家不同，或与 parent_key 重复")
            parent_id = home['id']
        works.append({
            'id': work_id, 'title_original': w['title_original'], 'title_zh': w['title_zh'],
            'title_zh_status': w['title_zh_status'] if w['title_zh'] else None, 'aliases': w['aliases'],
            'composer_id': composer_ids[w.get('composer') if people else None], 'text_authors': w['text_authors'],
            'composition_year_start': None, 'composition_year_end': None, 'catalog_number': w['catalog_number'],
            'parent_id': parent_id, 'collection_title': w.get('collection_title'),
            'sequence': w['sequence'], 'genre': w['genre'], 'period': w['period'], 'languages': w['languages'],
            'original_scoring': None, 'duration_minutes': None,
            'voices_designated': [], 'voices_recommended': [], 'difficulty': None, 'summary': None,
            'tags': [{'tag_id': t, 'weight': 'core'} for t in core] +
                    [{'tag_id': t, 'weight': 'secondary'} for t in secondary if t not in core],
            'sources': [], 'scores': w['scores'],  # a chosen song always brings its cycle, so contained links resolve
            'review_status': 'pending', 'batch_id': batch['batch_id'],
        })
        for i, v in enumerate(w['versions'], 1):
            versions.append({'id': f'{work_id}-v{i}', 'work_id': work_id, 'label': v['label'], 'key': v['key'],
                             'range_low': None, 'range_high': None, 'tessitura_low': None, 'tessitura_high': None,
                             'voices': v['voices'], 'difficulty': None, 'assessments': [], 'scores': v['scores']})
    for extra in batch.get('add_versions', []):  # more scores of a work the repertoire already has
        target = next((w for w in works if w['id'] == extra['work_id']), None)
        if target is None:
            raise BatchError(f"{extra['work_id']} 不存在，不能补谱件版本")
        for v in extra['versions']:
            for link in v['scores']:
                if link['public_id'] in taken:
                    raise BatchError(f"{extra['work_id']}：谱件 {link['public_id']} 已关联到其他作品")
            number = 1 + max([int(x['id'].rsplit('-v', 1)[1]) for x in versions if x['work_id'] == extra['work_id']], default=0)
            versions.append({'id': f"{extra['work_id']}-v{number}", 'work_id': extra['work_id'], 'label': v['label'], 'key': v['key'],
                             'range_low': None, 'range_high': None, 'tessitura_low': None, 'tessitura_high': None,
                             'voices': v['voices'], 'difficulty': None, 'assessments': [], 'scores': v['scores']})
        notes.append(f"已有作品 {extra['work_id']}（{target['title_original']}）补 {len(extra['versions'])} 个谱件版本，其余字段不变")
    for a in batch.get('attach', []):
        target = next((w for w in works if w['id'] == a['id']), None)
        if a.get('parent_id'):  # the set is already in the repertoire
            home = next((w for w in works if w['id'] == a['parent_id']), None)
            if home is None or home['genre'] not in SET_GENRES or not target or home['composer_id'] != target['composer_id']:
                raise BatchError(f"{a['id']}：{a['parent_id']} 不是同一作曲家的已有套曲或曲集，不能挂接")
            home = home['id']
        elif a['parent_key'] not in ids:
            notes.append(f"{a['id']}：所属套曲 {a['parent_key']} 本次未导入，暂不挂接")
            continue
        else:
            home = ids[a['parent_key']]
        if target is None or target.get('parent_id'):
            raise BatchError(f"{a['id']} 不存在或已有所属作品，不能挂接")
        target['parent_id'] = home
        notes.append(f"已有作品 {a['id']}（{target['title_original']}）挂到 {target['parent_id']} 之下，其余字段不变")
    notes.insert(0, f"本次导入 {len(chosen)} 首作品（{', '.join(ids.values())}），未确认 {len(batch['works']) - len(chosen)} 首" if chosen
                 else f"本次不新增作品，只给 {len(batch['add_versions'])} 首已有作品补谱件版本")
    return data, notes


NODE_CHECK = r"""
const fs = require('fs'), path = require('path');
const [dataDir, catalogPath, root, batchId, ...extended] = process.argv.slice(2);
globalThis.window = globalThis;
require(path.join(root, 'js', 'composer-index.js'));
const Core = require(path.join(root, 'repertoire', 'repertoire-core.js'));
const read = name => JSON.parse(fs.readFileSync(path.join(dataDir, name + '.json'), 'utf8'));
const data = {works: read('works').works, versions: read('versions').versions, composers: read('composers').composers, tags: read('tags')};
const errors = Core.validate(data);
const rows = JSON.parse(fs.readFileSync(catalogPath, 'utf8'));
const people = window.ComposerIndex.build(rows);
const index = Core.buildIndex(data, {catalog: Core.makeCatalog(rows, raw => people.idsFor(raw))});
const links = [];
for (const w of index.works.values()) {
  if (batchId && w.batch_id !== batchId && !extended.includes(w.id)) continue;
  for (const s of w.scoreLinks) links.push({work: w.id, public_id: s.public_id, role: s.role, status: s.status});
}
process.stdout.write(JSON.stringify({errors, links}));
"""


def check_with_core(data_dir: Path, catalog: Path, batch_id: str | None, extended: list[str] = ()) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        script = Path(tmp) / 'check.js'
        script.write_text(NODE_CHECK, encoding='utf-8')
        done = subprocess.run(['node', str(script), str(data_dir), str(catalog), str(ROOT), batch_id or '', *extended],
                              capture_output=True, text=True, encoding='utf-8')
    if done.returncode:
        raise BatchError('校验脚本出错：' + done.stderr.strip()[-800:])
    return json.loads(done.stdout)


def append_items(text: str, key: str, items: list[str]) -> str:
    """Insert pre-formatted items at the end of a top-level list, keeping the rest of the file as it is."""
    start = text.index(f'"{key}": [') + len(f'"{key}": [')
    depth, i, in_str = 1, start, False
    while depth:
        ch = text[i]
        if in_str:
            if ch == '\\':
                i += 1
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch in '[{':
            depth += 1
        elif ch in ']}':
            depth -= 1
        i += 1
    end = i - 1  # the list's closing bracket
    body_end = len(text[:end].rstrip())
    joined = ',\n'.join(items)
    if text[start:body_end].strip():
        return text[:body_end] + ',\n' + joined + text[body_end:]
    return text[:start] + '\n' + joined + '\n  ' + text[end:]


def format_work(w: dict) -> str:
    groups = [['id', 'title_original', 'title_zh', 'title_zh_status', 'aliases'], ['composer_id'], ['text_authors'],
              ['composition_year_start', 'composition_year_end', 'catalog_number'], ['parent_id', 'collection_title', 'sequence'],
              ['genre', 'period', 'languages'], ['original_scoring', 'duration_minutes'],
              ['voices_designated', 'voices_recommended', 'difficulty'], ['summary'], ['tags'], ['sources'], ['scores'],
              ['review_status', 'batch_id']]
    lines = ['      ' + ', '.join(f'"{k}": ' + json.dumps(w[k], ensure_ascii=False) for k in g if k in w) for g in groups]
    return '    {\n' + ',\n'.join(line for line in lines if line.strip()) + '\n    }'


def set_parent(text: str, work_id: str, parent_id: str) -> str:
    """Fill one existing record's empty parent_id in place, leaving every other byte as it was."""
    start = text.index(f'"id": "{work_id}"')
    nxt = text.find('"id": "rep-', start + 1)
    end = nxt if nxt != -1 else len(text)
    block = text[start:end]
    if block.count('"parent_id": null') != 1:
        raise BatchError(f'找不到 {work_id} 的 parent_id')
    return text[:start] + block.replace('"parent_id": null', f'"parent_id": "{parent_id}"') + text[end:]


def render_files(source_dir: Path, before: dict, after: dict) -> dict[str, str]:
    out = {}
    for key, name in DATA_FILES.items():
        list_key = 'tags' if key == 'tags' else key
        old, new = before[key][list_key], after[key][list_key]
        added = new[len(old):]
        text = (source_dir / f'{name}.json').read_text(encoding='utf-8')
        for before_item, after_item in zip(old, new):
            if before_item == after_item:
                continue
            changed = {k for k in set(before_item) | set(after_item) if before_item.get(k) != after_item.get(k)}
            if key != 'works' or changed != {'parent_id'} or before_item['parent_id'] is not None:
                raise BatchError(f"{name}.json 只允许给已有作品补上所属套曲，{before_item.get('id')} 还改了 {sorted(changed)}")
            text = set_parent(text, after_item['id'], after_item['parent_id'])
        if added:
            fmt = format_work if key == 'works' else (lambda x: '    ' + json.dumps(x, ensure_ascii=False))
            text = append_items(text, list_key, [fmt(x) for x in added])
        if json.loads(text) != after[key]:
            raise BatchError(f'{name}.json 写入结果与预期不一致')
        out[name] = text
    return out


def run_import(args) -> dict:
    batch_dir, data_dir, catalog = Path(args.batch), Path(args.data_dir), Path(args.catalog)
    before = load_data(data_dir)
    after, notes = plan_import(batch_dir, before, args.assume_yes)
    files = render_files(data_dir, before, after)
    batch = read_json(batch_dir / 'batch.json')
    extended = [x['work_id'] for x in batch.get('add_versions', [])]
    with tempfile.TemporaryDirectory() as tmp:
        for name, text in files.items():
            write_text(Path(tmp) / f'{name}.json', text)
        result = check_with_core(Path(tmp), catalog, batch['batch_id'], extended)
    bad = [link for link in result['links'] if link['status'] != 'available']
    for line in notes:
        print(line)
    print(f"谱件关联 {len(result['links'])} 条，可用 {len(result['links']) - len(bad)} 条")
    if result['errors'] or bad:
        for e in result['errors'][:20]:
            print('校验错误：' + e)
        for link in bad[:20]:
            print(f"关联未通过：{link['work']} {link['public_id']} {link['role']} → {link['status']}")
        raise BatchError('校验未通过，没有写入任何文件')
    target = Path(args.out) if args.out else (data_dir if args.write else None)
    if target is None:
        print('试运行完成，未写入。加 --out 目录 写到副本，或 --write 写入正式数据。')
    else:
        target.mkdir(parents=True, exist_ok=True)
        for name, text in files.items():
            write_text(target / f'{name}.json', text)
        print(f'已写入 {target}')
    return {'notes': notes, 'links': result['links']}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--data-dir', default=str(DATA_DIR))
    parser.add_argument('--catalog', default=str(CATALOG))
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('export')
    p.add_argument('--batch', required=True, help='批次目录，如 imports/repertoire_tags/batch-001-dichterliebe')
    p.add_argument('--composer', required=True, help='作曲家原名，如 "Robert Schumann"')
    p.add_argument('--match', required=True, help='在标题和作品出处里匹配的正则，如 "Op\\. 48\\b"')
    p.add_argument('--period', action='append', default=None,
                   help='著录的时期 id，如 romantic；只管一部套曲写 "套曲名=20th-late"，可写多次；不确定就不填')
    p.add_argument('--poet', action='append', default=None,
                   help='由审核人写明诗人：整批写 "Wilhelm Müller / 威廉·米勒"；只管一部套曲写 "套曲名=原名 / 中文名"，'
                        '只管一首写 "Op. 43 No. 1=原名 / 中文名"，可写多次；末尾可加（分工），几个人用「 + 」隔开，民歌写 佚名（德国民歌）')
    p.add_argument('--genre', action='append', default=None,
                   help='由审核人写明套曲体裁：song-cycle 或 song-collection；只管一部写 "套曲名=song-cycle"，可写多次。'
                        '只用于乐谱库没有声乐套曲类整套谱、体裁无从判断的套曲')
    p.add_argument('--force', action='store_true')
    p = sub.add_parser('sheet')
    p.add_argument('--batch', required=True)
    p.add_argument('--force', action='store_true')
    p = sub.add_parser('import')
    p.add_argument('--batch', required=True)
    p.add_argument('--out', help='写到这个目录（副本），不动正式数据')
    p.add_argument('--write', action='store_true', help='写入 repertoire/data')
    p.add_argument('--assume-yes', action='store_true', help='把未填写的确认当作同意，仅用于预览')
    for stream in (sys.stdout, sys.stderr):  # Chinese messages on a GBK Windows console
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    args = parser.parse_args(argv)
    if getattr(args, 'write', False) and getattr(args, 'assume_yes', False):
        parser.error('--assume-yes 只能用于预览，不能和 --write 一起用')
    try:
        {'export': export, 'sheet': sheet, 'import': run_import}[args.command](args)
    except BatchError as exc:
        print('错误：' + str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
