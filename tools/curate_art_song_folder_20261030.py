"""Compile reviewed art-song metadata; no changes to source PDFs or public catalog."""
import json,re,unicodedata
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'output/local_sheetmusic/2026-10-30/art_song_folder'
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def main():
    rows=read(BASE/'source_inventory.json');meta=read(BASE/'metadata_overrides.json')
    foreign={186:'Серенада Дон Жуана（唐璜小夜曲）, Op.38 No.1',187:'Серенада Дон Жуана（唐璜小夜曲）, Op.38 No.1',191:'Благословляю вас, леса（祝福你，森林）, Op.47 No.5',196:'Ich stand in dunklen Träumen, Op.13 No.1',197:'Lorelei（罗蕾莱）',198:'Sie liebten sich beide, Op.13 No.2',204:'In dem Schatten meiner Locken',206:'Mignon II（Nur wer die Sehnsucht kennt）',215:'Die beiden Grenadiere（两个掷弹兵）, Op.49 No.1',216:'Die beiden Grenadiere（两个掷弹兵）, Op.49 No.1',217:'Die beiden Grenadiere（两个掷弹兵）, Op.49 No.1',218:'Ich grolle nicht, Op.48 No.7',219:'Widmung（献词）, Op.25 No.1',220:'Widmung（献词）, Op.25 No.1',221:'Die Lotosblume（莲花）, Op.25 No.7'}
    entries=[];key_pattern=r'(?<![A-Za-z])((?:降|升|b|#)?[A-G](?:-(?:降|升|b|#)?[A-G])?)(?:调)?(?![A-Za-z])'
    for row in rows:
        n=row['n']
        if n==324:continue
        stem=unicodedata.normalize('NFKC',Path(row['relative_path']).stem).strip()
        title=re.sub(key_pattern,' ',stem).strip(' -')
        for text in ['王月明','邓垚、王威版','徐志摩词张瑞曲','郑燮','钢琴与人声','(原)']:title=title.replace(text,'')
        title=re.sub(r'\s+',' ',title).strip(' -')
        e=dict(n=n,title=foreign.get(n,title),work='',category='艺术歌曲',sub_category='',voice_types='独唱、钢琴',voice_count='1',tonality='',language='汉语' if n<184 else '英语',edition='用户提供的乐谱PDF；按现存谱页收录',notes='',contents=[])
        e.update(meta[str(n)])
        match=re.search(key_pattern,stem)
        if 'tonality' not in meta[str(n)] and match:
            key=match.group(1);key=re.sub(r'b(?=[A-G])','降',key);key=re.sub(r'#(?=[A-G])','升',key);e['tonality']=key.replace('-','→')+'调'
        entries.append(e)
    counts=Counter(r['composer'] for r in read(ROOT/'data.json') if '、' not in r['composer']);alias={}
    for value,_ in counts.most_common():
        first=value.split('/')[0].strip().casefold()
        if first.isascii():alias.setdefault(first,value)
    for e in entries:e['composer']='、'.join(alias.get(name.split('/')[0].strip().casefold(),name) for name in e['composer'].split('、'))
    titles=Counter((e['composer'],e['title']) for e in entries);seen=Counter()
    for e in entries:
        key=(e['composer'],e['title'])
        if titles[key]>1:
            seen[key]+=1;e['title']+='（'+(e['tonality'] or '谱版'+str(seen[key]))+'）'
    titles=Counter((e['composer'],e['title']) for e in entries);seen=Counter()
    for e in entries:
        key=(e['composer'],e['title'])
        if titles[key]>1:seen[key]+=1;e['title']+='〔谱版'+str(seen[key])+'〕'
    import sys
    sys.path.insert(0,str(ROOT));from validate_library import ALLOWED_CATEGORIES,CANONICAL_LANGUAGES
    assert len(entries)==352 and sum(r['page_count'] for r in rows if r['n']!=324)==2519
    pages={r['n']:r['page_count'] for r in rows}
    for e in entries:
        assert e['category'] in ALLOWED_CATEGORIES,(e['n'],e['category'])
        assert e['language'] in CANONICAL_LANGUAGES,(e['n'],e['language'])
        assert e['title'] and e['composer'] and e['voice_types']
        assert all(1<=c['pdf_page']<=pages[e['n']] for c in e['contents'])
    (BASE/'metadata.json').write_text(json.dumps(dict(entries=entries),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (BASE/'additional_skips.json').write_text(json.dumps([dict(n=324,kept_n=323,reason='All four page streams and rendered pixels identical; filename key differs, not an actual transposition.')],ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(curated=len(entries),pages=2519,languages=Counter(e['language'] for e in entries),categories=Counter(e['category'] for e in entries)),ensure_ascii=False))
if __name__=='__main__':main()
