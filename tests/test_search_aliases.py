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


if __name__ == '__main__':
    unittest.main()
