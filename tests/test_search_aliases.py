import shutil
import subprocess
import unittest
from pathlib import Path
from tests.test_composer_navigation import PRELUDE

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which('node'), 'Node.js required')
class SearchAliasesTest(unittest.TestCase):
    def test_common_chinese_names_and_composer_pinyin(self):
        code = PRELUDE + r"""
vm.runInContext(fs.readFileSync('js/search-aliases.js','utf8'),context);
evaluate(`musicData=[
 {id:1,public_id:'a',title:'Una furtiva lagrima/一滴隐秘的泪',composer:'Gaetano Donizetti/多尼采蒂'},
 {id:2,public_id:'b',title:'Der Bote / 信使',composer:'Robert Franz/罗伯特·弗兰茨'},
 {id:3,public_id:'c',title:'Die Forelle / 鳟鱼, D. 550',composer:'Franz Schubert/舒伯特'},
 {id:4,public_id:'d',title:'Se non mi rendi il mio tesoro',composer:'Georg Friedrich Händel/亨德尔'},
 {id:5,public_id:'e',title:'Il mio tesoro',composer:'Wolfgang Amadeus Mozart/莫扎特'},
 {id:6,public_id:'f',title:'Caro mio ben（我亲爱的）',composer:'Tommaso Giordani/托马索·乔尔达尼'}];initComposerDirectory(musicData);`);
const find=query=>JSON.parse(evaluate(`JSON.stringify(musicData.filter(item=>matchesSearch(item,${JSON.stringify(query)})).map(item=>item.id))`));
assert.deepEqual(find('偷洒一滴泪'),[1]);assert.deepEqual(find('卡罗米奥本'),[6]);assert.deepEqual(find('我的宝贝'),[5]);
assert.deepEqual(find('shubote'),[3]);assert.deepEqual(find('Shu Bo Te'),[3]);assert.deepEqual(find('mozhate'),[5]);
assert.deepEqual(find('bote'),[2],'a piece of pinyin must not match a composer');
assert.deepEqual(find('shubote forelle'),[3]);
const search=query=>evaluate(`musicData=catalog;musicData.filter(item=>matchesSearch(item,${JSON.stringify(query)})).map(item=>item.title+'|'+item.work).join('#')`);
assert.match(search('一滴隐秘的泪'),/偷洒一滴泪/,'a former Chinese name still finds the aria');
assert.match(search('法斯塔夫'),/Falstaff/);assert.equal(search('法斯塔夫'),search('法尔斯塔夫'));
assert.equal(search('魔弹射手'),search('自由射手'));assert.match(search('爱戴尊敬荣光'),/Macbeth/);
"""
        result = subprocess.run(['node', '-e', code], cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)

    def test_traditional_characters_and_run_on_composer_names(self):
        code = PRELUDE + r"""
vm.runInContext(fs.readFileSync('js/search-aliases.js','utf8'),context);
const count=query=>evaluate(`musicData=catalog;musicData.filter(item=>matchesSearch(item,${JSON.stringify(query)})).length`);
for(const [traditional,simplified] of [['費加羅','费加罗'],['貝多芬','贝多芬'],['後宮誘逃','后宫诱逃'],['莫札特','莫扎特'],['藝術歌曲','艺术歌曲']]) {
 assert(count(simplified)>0,simplified);assert.equal(count(traditional),count(simplified),traditional);
}
const cycle=count('舒伯特 冬之旅');assert(cycle>0);
for(const query of ['舒伯特冬之旅','舒伯特的冬之旅','冬之旅舒伯特']) assert.equal(count(query),cycle,query);
const song={title:'Gute Nacht/晚安',work:'Winterreise/冬之旅',composer:'Franz Schubert/舒伯特'};
context.song=song;evaluate('musicData=[song];initComposerDirectory(musicData);');
assert(context.matchesSearch(song,'舒伯特晚安'));
assert(!context.matchesSearch(song,'舒曼晚安'),'another composer must not match');
assert(!context.matchesSearch(song,'舒伯特魔王'),'another work must not match');
const {simplify}=context.SearchAliases;
assert.equal(simplify('聲樂 Lied 后'),'声乐 Lied 后');assert.equal(simplify(simplify('後裏鐘著')),simplify('後裏鐘著'));
"""
        result = subprocess.run(['node', '-e', code], cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)

    def test_rules_for_the_whole_catalogue(self):
        code = PRELUDE + r"""
vm.runInContext(fs.readFileSync('js/search-aliases.js','utf8'),context);
const rows=[
 {id:1,title:'Der Hölle Rache/地狱的复仇',work:'Die Zauberflöte, K. 620/魔笛',composer:'Wolfgang Amadeus Mozart/莫扎特',language:'德语',category:'歌剧咏叹调'},
 {id:2,title:'Voi che sapete/你们可知道',work:'Le nozze di Figaro, K. 492/费加罗的婚礼',composer:'Wolfgang Amadeus Mozart/莫扎特',language:'意大利语',category:'歌剧咏叹调'},
 {id:3,title:'Gute Nacht/晚安',work:'Winterreise/冬之旅',composer:'Franz Schubert/舒伯特',language:'德语',category:'艺术歌曲'},
 {id:4,title:'Clair de lune/月光',composer:'Claude Debussy/德彪西',language:'法语',category:'艺术歌曲'},
 {id:5,title:'思乡',composer:'黄自',language:'汉语',category:'艺术歌曲',search_text:'钢琴伴奏，附德语译文'}
].map(row=>({...row,filename:'fixture.pdf'}));
context.rows=rows;evaluate('musicData=rows;initComposerDirectory(musicData);');
const search=text=>JSON.parse(evaluate(`JSON.stringify((()=>{const found=searchCatalog(${JSON.stringify(text)});return [found.outcome,[...found.scores.keys()].map(item=>item.id)]})())`));
const suggest=text=>{search(text);return JSON.parse(evaluate(`JSON.stringify(suggestSearches(compileSearchQuery(${JSON.stringify(text)})))`));};
assert.deepEqual(search('莫扎特 德语'),['exact',[1]]);assert.deepEqual(search('莫扎特 意大利文'),['exact',[2]]);
assert.deepEqual(search('莫扎特歌剧咏叹调'),['exact',[1,2]]);assert.deepEqual(search('中文'),['exact',[5]]);
assert.deepEqual(search('魔笛 地狱'),['exact',[1]]);assert.deepEqual(search('魔笛地狱'),['near',[1]],'work and aria written together');
assert.deepEqual(search('modi'),['near',[1]]);assert.deepEqual(search('dongzhilv'),['near',[3]]);assert.deepEqual(search('dong zhi lu'),['near',[3]]);
assert.deepEqual(search('shubote dongzhilü'),['near',[3]]);
assert.deepEqual(search('dongzh'),['none',[]],'half a syllable is not a name');
assert.deepEqual(search('魔笛月光'),['none',[]],'pieces must belong to one score');
assert.deepEqual(suggest('德彪希'),['德彪西']);assert.deepEqual(suggest('舒伯特 冬之侣'),['舒伯特 冬之旅']);
assert.deepEqual(suggest('莫扎特 费加洛'),['莫扎特 费加罗的婚礼']);assert.deepEqual(suggest('周杰伦'),[]);
const typed=text=>{element('searchInput').value=text;context.performSearch();};
typed('德彪希');assert.match(element('noResult').innerHTML,/您是不是想找/);assert.match(element('noResult').innerHTML,/data-suggested-search="德彪西"/);
for(const [text,ids] of [['德布西',[4]],['德布西月光',[4]],['费加罗',[2]]]) assert.deepEqual(search(text),['exact',ids],text);
const other=(row,text)=>{context.other={title:'x',...row};return evaluate(`musicData=[other];initComposerDirectory(musicData);matchesSearch(other,${JSON.stringify(text)})`);};
assert(other({composer:'Jules Massenet/马斯奈'},'马斯内'));assert(other({composer:'Charles-Marie Widor'},'维多尔'));
assert(other({composer:'J.S. Bach/巴赫'},'巴哈'));assert(!other({composer:'Johann Christian Bach'},'巴哈'));
assert(other({work:'Don Giovanni, K. 527/唐璜'},'唐乔万尼'));assert(other({work:'Un ballo in maschera/假面舞会'},'化装舞会'));
evaluate('musicData=rows;initComposerDirectory(musicData);');
typed('魔笛地狱');assert.match(element('listTitle').innerText,/相近结果/);assert.equal(element('filteredCount').innerText,'1 份乐谱资料');
typed('魔笛');assert.match(element('listTitle').innerText,/的搜索结果/);
"""
        result = subprocess.run(['node', '-e', code], cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)

    def test_a_composer_name_inside_a_longer_name_is_another_person(self):
        code = PRELUDE + r"""
vm.runInContext(fs.readFileSync('js/search-aliases.js','utf8'),context);
const rows=['Johann Sebastian Bach/巴赫','Jacques Offenbach/奥芬巴赫','Giuseppe Verdi/威尔第','Claudio Monteverdi/蒙特威尔第','Johann Strauss II/小约翰·施特劳斯','罗忠镕']
 .map((composer,index)=>({id:index+1,title:'x',composer,category:'艺术歌曲',filename:'fixture.pdf'}));
rows.push({...rows[1],id:7,title:'巴赫主题'});
context.rows=rows;evaluate('musicData=rows;initComposerDirectory(musicData);');
const find=text=>JSON.parse(evaluate(`JSON.stringify([...searchCatalog(${JSON.stringify(text)}).scores.keys()].map(item=>item.id))`));
assert.deepEqual(find('巴赫'),[1,7],'a title may still name him');assert.deepEqual(find('巴哈'),[1]);
assert.deepEqual(find('奥芬巴赫'),[2,7]);assert.deepEqual(find('威尔第'),[3]);assert.deepEqual(find('蒙特威尔第'),[4]);
assert.deepEqual(find('施特劳斯'),[5]);assert.deepEqual(find('约翰施特劳斯'),[5]);
assert.deepEqual(find('忠镕'),[6],'part of a name still works');assert.deepEqual(find('芬巴赫'),[2,7]);
element('composerInput').value='巴哈';context.applyFilters();assert.equal(element('filteredCount').innerText,'1 份乐谱资料');
element('composerInput').value='芬巴';context.applyFilters();assert.equal(element('filteredCount').innerText,'2 份乐谱资料');
"""
        result = subprocess.run(['node', '-e', code], cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)


if __name__ == '__main__':
    unittest.main()
