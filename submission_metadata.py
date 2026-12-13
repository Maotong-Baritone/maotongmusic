"""Conservative catalog formatting suggestions for the submission editor."""

import ast
import re
import unicodedata
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path


SITE_SCRIPT = Path(__file__).resolve().parent / 'js' / 'composer-index.js'
HAN = re.compile(r'[\u3400-\u9fff]')
CATALOG_MARKERS = {
    'op': 'Op.', 'no': 'No.', 'd': 'D.', 'k': 'K.', 'kv': 'KV',
    'bwv': 'BWV', 'hwv': 'HWV', 'wwv': 'WWV', 'sc': 'SC',
}
CATALOG_FORMAT = re.compile(
    r'(?<![\w.])(' + '|'.join(CATALOG_MARKERS) + r')\s*\.?\s*(?=[0-9])', re.I,
)
NAME_SUFFIXES = {'i', 'ii', 'iii', 'iv', 'v', 'jr', 'sr'}


def name_key(value):
    folded = unicodedata.normalize('NFKD', value).casefold()
    return ''.join(char for char in folded if char.isalnum())


def surname_key(spelling):
    parts = spelling.split('/')[0].split()
    if len(parts) > 1 and name_key(parts[-1]) in NAME_SUFFIXES:
        parts.pop()
    return name_key(parts[-1]) if parts else ''


def site_composer_groups():
    """Use the site's existing literal alias table without running the script."""
    try:
        source = SITE_SCRIPT.read_text(encoding='utf-8')
        match = re.search(r'^[ \t]*const COMPOSER_NAME_GROUPS = (\[.*?^[ \t]*\]);', source, re.S | re.M)
        return ast.literal_eval(match.group(1)) if match else []
    except (OSError, SyntaxError, ValueError):
        return []


def composer_choices(value, catalog):
    lookup = defaultdict(set)
    canonical = {}
    groups = site_composer_groups()
    for group in groups:
        for spelling in group:
            canonical[name_key(spelling)] = group[0]
            if '/' in spelling:
                canonical[name_key(spelling.split('/')[0])] = group[0]

    for spelling in {item.get('composer') or '' for item in catalog}:
        if not spelling or re.search(r'[、;；]|[（(]', spelling):
            continue
        standard = canonical.get(name_key(spelling), re.sub(r'\s*[/／]\s*', '/', spelling.strip()))
        for alias in [spelling, *re.split(r'[/／]', spelling), *standard.split('/')]:
            lookup[name_key(alias)].add(standard)

    for group in groups:
        standard = group[0]
        aliases = {alias.strip() for spelling in group for alias in (spelling, *spelling.split('/'))}
        for alias in aliases:
            # A search alias can be a first name. Require a stronger match for cataloging.
            if (re.fullmatch(r'[A-Za-z]+', alias)
                    and SequenceMatcher(None, name_key(alias), surname_key(standard)).ratio() < .8):
                continue
            lookup[name_key(alias)].add(standard)

    entered = name_key(value)
    matches = lookup.get(entered, set()).copy()
    if re.fullmatch(r'[A-Za-z]+', value.strip()):
        # A shared surname is ambiguous even if it is a site's search shortcut.
        surname_matches = {name for spellings in lookup.values() for name in spellings
                           if surname_key(name) == entered}
        if matches or len(surname_matches) > 1:
            matches.update(surname_matches)
    return sorted(matches)


def format_score_title(value):
    cleaned = ' '.join(value.split())
    parts = re.split(r'[/／]', cleaned)
    if len(parts) == 2 and re.search(r'[A-Za-z]', parts[0]) and not HAN.search(parts[0]) and HAN.search(parts[1]):
        cleaned = ' / '.join(part.strip() for part in parts)
    return CATALOG_FORMAT.sub(lambda match: CATALOG_MARKERS[match[1].lower()] + ' ', cleaned)


def suggest_metadata(submission, catalog):
    suggestions = []
    composer = submission['composer']
    choices = composer_choices(composer, catalog) if composer.strip() else []
    if len(choices) == 1 and choices[0] != composer and len(choices[0]) <= 200:
        suggestions.append({'field': 'composer', 'label': '作曲家', 'current': composer,
                            'value': choices[0], 'basis': '曲库姓名或站内别名唯一匹配'})

    for field, label in (('title', '曲名'), ('work', '所属作品')):
        current = submission.get(field, '')
        cleaned = format_score_title(current)
        if cleaned != current and len(cleaned) <= 200:
            suggestions.append({'field': field, 'label': label, 'current': current, 'value': cleaned,
                                'basis': '统一原文与中文的分隔、空格和作品号格式'})
    return {'suggestions': suggestions, 'composer_choices': choices if len(choices) > 1 else []}
