"""Freeze the bibliographic description checked against the three source books."""
import json
import uuid
from pathlib import Path
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/literature_trial/2026-10-29'
SUBJECTS=[('musicology','音乐学与音乐史'),('theory','乐理与作曲技术'),('performance','表演与教学'),
          ('aesthetics','音乐美学与评论'),('composer-studies','作曲家与作品研究'),('language','语言、歌词与译释'),
          ('technology','音乐科技与制作'),('reference','研究方法与参考资料')]
TYPES=[('book','书籍'),('article','论文与期刊文章'),('thesis','学位论文'),('primary-source','史料与书信'),
       ('interview','访谈与讲座'),('libretto','剧本与台本')]


def main():
    inventory=json.loads((OUT/'source_inventory.json').read_text(encoding='utf-8'))
    people=lambda id,name,**extra:dict(id=id,name=name,**extra)
    docs=[
      dict(title='论瓦格纳与马勒',original_title='Versuch über Wagner；Mahler. Eine musikalische Physiognomik',
           work_id='adorno-wagner-mahler',authors=[people('theodor-w-adorno','Theodor W. Adorno/阿多诺')],
           translators=[people('peng-bei','彭蓓',role='全书中译')],is_translation=True,
           publisher='上海人民出版社',year=2022,edition='2022年7月第1版；阿多诺选集',isbn='9787208175976',
           subjects=['musicology','aesthetics','composer-studies'],tags=['音乐哲学','音乐批评','瓦格纳研究','马勒研究'],
           purpose='专著',languages=['汉语'],text_status='扫描版（无正文文本层）',
           related_composers=[people('richard-wagner','Richard Wagner/瓦格纳',has_scores=True),people('gustav-mahler','Gustav Mahler/马勒',has_scores=False)],
           summary='收录阿多诺关于瓦格纳与马勒的两部研究，涉及音乐思想、作品形式与历史语境。',
           notes='中文译本。保留封面、版权页、目录、索引、译后记及原文件附页。原书签中部分标题页定位与实际页面不同，以下定位采用核对后的PDF页码。',
           contents=[dict(title='总目录',pdf_page=11),dict(title='试论瓦格纳（标题页）',pdf_page=13),dict(title='马勒——一种音乐的面相（标题页）',pdf_page=165)]),
      dict(title='Concise Introduction to Tonal Harmony',original_title='',work_id='concise-introduction-tonal-harmony',
           authors=[people('l-poundie-burstein','L. Poundie Burstein'),people('joseph-n-straus','Joseph N. Straus')],
           translators=[],is_translation=False,publisher='W. W. Norton & Company',year=2016,
           edition='第1版，电子书版',isbn='9780393270440',subjects=['theory'],
           tags=['基础乐理','和声','声部进行','对位','曲式分析'],purpose='教材',languages=['英语'],
           text_status='可检索文本',related_composers=[],
           summary='从基础记谱、和声与声部进行，逐步介绍自然音体系、半音和声和曲式，并附练习、自测与索引。',
           notes='两位作者按题名页署名。电子书ISBN与纸本ISBN不同，本条记录电子书ISBN；保留原文件614页，实际PDF页码不等于书内引用页码。',
           contents=[dict(title='简目',pdf_page=7),dict(title='详细目录',pdf_page=9),dict(title='第一部分：Fundamentals',pdf_page=22)]),
      dict(title='The Interpretation of French Song',original_title='',work_id='interpretation-french-song',
           authors=[people('pierre-bernac','Pierre Bernac')],
           translators=[people('winifred-radford','Winifred Radford',role='歌词英译')],is_translation=False,
           publisher='W. W. Norton & Company',year=1978,edition='Norton Library版，扫描本',isbn='9780393008784',
           subjects=['performance','language','composer-studies'],tags=['声乐','法语咬字','艺术歌曲','歌词译释','演唱诠释'],
           purpose='演唱与诠释参考',languages=['英语','法语'],text_status='扫描版（含OCR文本，识别有误差）',
           related_composers=[people('hector-berlioz','Hector Berlioz/柏辽兹',has_scores=True),people('charles-gounod','Charles Gounod/古诺',has_scores=True),people('jules-massenet','Jules Massenet/马斯奈',has_scores=True)],
           summary='讨论法语演唱、歌曲诠释与法国艺术歌曲，结合歌词及其英语译文提供作品解读。',
           notes='Winifred Radford署名为歌词译者，并非整书译者。本条按版权页记录1978年Norton Library版；原扫描包含数字化说明、索引、手写笔记与封底。',
           contents=[dict(title='目录',pdf_page=9),dict(title='歌曲标题索引',pdf_page=337),dict(title='首句索引',pdf_page=341),dict(title='作曲家索引',pdf_page=345)])
    ]
    for n,(doc,source) in enumerate(zip(docs,inventory),1):
        id=str(uuid.uuid5(uuid.NAMESPACE_URL,'maotongmusic:literature:sha256:'+source['sha256']))
        doc.update(id=id,document_type='book',page_count=source['page_count'],file_size=source['file_size'],
                   sha256=source['sha256'],storage_key=f'literature/{id[:2]}/{id}.pdf',cover=f'img/literature/{id}.jpg',
                   added_at='2026-10-29',source='用户提供的PDF文件')
        target=ROOT/doc['cover']; target.parent.mkdir(parents=True,exist_ok=True)
        with Image.open(OUT/f'previews/{n:02d}/page-0001.jpg') as img:
            img.thumbnail((500,650));img.convert('RGB').save(target,quality=87)
    dataset={'schema_version':1,'subjects':[dict(id=id,label=label) for id,label in SUBJECTS],
             'document_types':[dict(id=id,label=label) for id,label in TYPES],'documents':docs}
    (OUT/'draft_catalog.json').write_text(json.dumps(dataset,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    if not (ROOT/'literature.json').exists():
        (ROOT/'literature.json').write_text(json.dumps(dict(dataset,documents=[]),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (OUT/'authorization.json').write_text(json.dumps({'user_instruction':'好的，开始实装，并上传几个书籍',
        'classification_choice':'8个宽方向＋细分标签（推荐）','source_root':'C:/Users/yumao/Desktop/Sheetmusic/书',
        'selected_count':3,'rights_review_status':'deferred_by_user','rights_confirmed':False,
        'files':[{'n':r['n'],'sha256':r['sha256'],'source_path':r['source_path']} for r in inventory]},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'books':len(docs),'pdf_pages':sum(d['page_count'] for d in docs),'directions':len(SUBJECTS)},ensure_ascii=False))


if __name__=='__main__':main()
