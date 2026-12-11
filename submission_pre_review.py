"""Read local score evidence and suggest metadata for an administrator to check."""

import json
import math
import re
import sys
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

import pymupdf

from validate_library import CANONICAL_LANGUAGES
from submission_metadata import composer_choices


OCR_LANGUAGES = {
    '意大利语': 'ita', '法语': 'fra', '德语': 'deu',
    '西班牙语': 'spa', '拉丁语': 'lat', '英语': 'eng',
}
EXCERPT_CATEGORIES = {'歌剧咏叹调', '歌剧重唱', '艺术歌曲', '音乐剧选段'}
CATALOG_NUMBER = re.compile(r'[,]?\s+(?:SC|Op\.?|D\.?|K\.?|KV|HWV|BWV|WWV)\s*\d+[\w.]*$', re.I)


def key(text):
    decomposed = unicodedata.normalize('NFKD', text or '').casefold()
    letters = (c for c in decomposed if not unicodedata.combining(c))
    return ' '.join(''.join(c if c.isalnum() else ' ' for c in letters).split())


def aliases(text, *, strip_number=False):
    parts = re.split(r'[/／]', text or '')
    if strip_number:
        parts = [CATALOG_NUMBER.sub('', part.strip()) for part in parts]
    return {normalized for part in parts if (normalized := key(part))}


def names(text):
    variants = aliases(text)
    surnames = {part.split()[-1] for part in variants if part.isascii() and len(part.split()[-1]) >= 4}
    return variants | surnames


def evidence_page(terms, pages):
    phrases = [f' {term} ' for term in terms if len(term) >= (4 if term.isascii() else 2)]
    return next((number for number, text in pages if any(phrase in text for phrase in phrases)), None)


def native_printed_number(page):
    if page.rotation:
        return None
    numbers = set()
    for block in page.get_text('blocks'):
        _, top, _, bottom, content, _, kind = block
        if kind or not (bottom <= page.rect.height * .13 or top >= page.rect.height * .90):
            continue
        for line in content.splitlines():
            if re.fullmatch(r'[1-9]\d{0,3}', line.strip()):
                numbers.add(int(line))
    return next(iter(numbers)) if len(numbers) == 1 else None


def inspect_submission(path, submission, catalog, *, tessdata):
    findings = []
    pages = []
    samples = []
    printed_offsets = []
    model_dir = Path(tessdata)
    preferred = OCR_LANGUAGES.get(submission.get('language'), 'ita')
    languages = [code for code in dict.fromkeys((preferred, 'eng'))
                 if (model_dir / f'{code}.traineddata').is_file()]
    ocr_failed = False
    with pymupdf.open(path) as document:
        if not document.is_pdf or document.needs_pass or not document.page_count:
            raise ValueError('无法读取这份 PDF。')
        count = document.page_count
        indices = sorted({0, min(1, count - 1), count // 2, count - 1})
        for index in indices:
            page = document[index]
            native = page.get_text()[:18000]
            printed = native_printed_number(page)
            if printed is not None:
                printed_offsets.append(printed - index)
            extracted = native
            method = 'PDF 文字'
            if len(key(native)) < 180 and languages:
                width, height = page.rect.width, page.rect.height
                # Bound memory even when a submitted page declares an unusually large size.
                dpi = int(min(300, 72 * math.sqrt(8_000_000 / max(1, width * height)),
                              72 * 4096 / max(1, width, height)))
                if dpi > 0:
                    try:
                        ocr = page.get_textpage_ocr(language='+'.join(languages), dpi=dpi,
                                                    full=True, tessdata=str(model_dir))
                        extra = page.get_text(textpage=ocr)[:18000]
                        if extra.strip():
                            extracted = native + '\n' + extra
                            method = '谱页 OCR'
                    except (RuntimeError, ValueError):
                        ocr_failed = True
            samples.append((index + 1, f' {key(extracted)} '))
            lines = [' '.join(line.split()) for line in extracted.splitlines() if len(key(line)) >= 4]
            pages.append({'number': index + 1, 'method': method,
                          'excerpt': '\n'.join(dict.fromkeys(lines[:14]))[:480]})

    summary = f'PDF 共 {count} 页。'
    if len(indices) > 1 and len(printed_offsets) == len(indices) and len(set(printed_offsets)) == 1:
        start = printed_offsets[0]
        summary += f'抽查可读的谱面页码为 {start}–{start + count - 1}。'
    if not languages and any(len(excerpt.strip()) < 180 for _, excerpt in samples):
        findings.append('本机缺少可用的 OCR 语言数据，当前仅依据 PDF 文字。')
    elif ocr_failed:
        findings.append('部分谱页的 OCR 未完成，请查看原谱。')

    suggestions = []
    candidates = []
    composer_terms = names(submission.get('composer'))
    relevant = [item for item in catalog if item.get('public_id') != submission.get('public_id')
                and composer_terms.intersection(names(item.get('composer')))]
    composers = {item['composer'] for item in relevant}
    standard_names = composer_choices(submission.get('composer') or '', catalog)
    unambiguous_composer = len(composers) == 1 and len(standard_names) <= 1
    composer_page = None
    if unambiguous_composer:
        composer = next(iter(composers))
        composer_page = evidence_page(names(composer), samples)
        if composer_page:
            suggestions.append({'field': 'composer', 'label': '作曲家', 'value': standard_names[0] if standard_names else composer,
                                'page': composer_page, 'basis': '谱面姓名与曲库写法相符'})

    works = {}
    for item in relevant:
        work = item.get('work')
        if work and work not in works:
            works[work] = evidence_page(aliases(work, strip_number=True), samples)
    work_hits = {work: page for work, page in works.items() if page}
    work_alias_groups = {frozenset(aliases(work, strip_number=True)) for work in work_hits}
    work_numbers = {key(match.group()) for work in work_hits for part in re.split(r'[/／]', work)
                    if (match := CATALOG_NUMBER.search(part.strip()))}
    if unambiguous_composer and len(work_alias_groups) == 1 and len(work_numbers) <= 1:
        work = max(work_hits, key=len)
        suggestions.append({'field': 'work', 'label': '所属作品', 'value': work,
                            'page': work_hits[work], 'basis': '谱面作品名与曲库条目相符'})

    submitted_titles = aliases(submission.get('title'))
    matches = []
    for item in relevant:
        item_titles = aliases(item.get('title'))
        exact = submitted_titles.intersection(item_titles)
        score = max((SequenceMatcher(None, a, b).ratio() for a in submitted_titles for b in item_titles), default=0)
        same_work = item.get('work') in work_hits
        if exact or score >= .83 or same_work:
            page = evidence_page(exact, samples)
            matches.append((bool(exact), bool(page), same_work, score, item, page))
    matches.sort(key=lambda row: row[:4], reverse=True)
    for exact, _, same_work, _, item, page in matches[:5]:
        candidates.append({k: item.get(k) for k in ('id', 'title', 'work', 'language', 'category', 'voice_types')}
                          | {'page': page, 'basis': '曲名相同' if exact else ('谱面显示同一所属作品' if same_work else '曲名相近')})

    exact_matches = [(item, page) for exact, _, _, _, item, page in matches if exact]
    if composer_page and exact_matches and all(
        page and item.get('category') in EXCERPT_CATEGORIES
        and (not work_hits or item.get('work') in work_hits) for item, page in exact_matches
    ):
        identities = {frozenset(aliases(item.get('work'))) for item, _ in exact_matches}
        if len(composers) == 1 and len(identities) == 1:
            for field, label in (('language', '原文演唱语言'), ('category', '分类')):
                values = {item.get(field) for item, _ in exact_matches}
                if len(values) != 1:
                    continue
                value = next(iter(values))
                if value and (field != 'language' or value in CANONICAL_LANGUAGES - {'多语种', '无词'}):
                    suggestions.append({'field': field, 'label': label, 'value': value,
                                        'page': exact_matches[0][1], 'basis': '谱面曲名与曲库相符，沿用同曲记录候选'})

    return {'summary': summary, 'suggestions': suggestions, 'candidates': candidates,
            'pages': pages, 'findings': findings}


if __name__ == '__main__':
    job = json.load(sys.stdin)
    catalog = json.loads(Path(job.pop('catalog_path')).read_text(encoding='utf-8'))
    print(json.dumps(inspect_submission(catalog=catalog, **job), ensure_ascii=False))
