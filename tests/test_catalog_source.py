import shutil
import subprocess
import unittest
from pathlib import Path
from tests.test_composer_navigation import PRELUDE

ROOT=Path(__file__).resolve().parents[1]

@unittest.skipUnless(shutil.which('node'), 'Node.js required')
class CatalogSourceTest(unittest.TestCase):
    def run_js(self, code):
        result=subprocess.run(['node','-e',code],cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
        self.assertEqual(result.returncode,0,result.stderr or result.stdout)

    def test_live_pointer_updates_deletions_and_checks_integrity_without_static_fallback(self):
        self.run_js(r"""
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),crypto=require('node:crypto');
let bundle={schema_version:1,scores:[{title:'重复曲目'}],logs:[],literature:{documents:[]},lyrics:{'1':{translation:'译文'}}};
let requests=[],broken=false,tamper=false,invalidKey=false;
function bytes(){return new TextEncoder().encode(JSON.stringify(bundle));}
function hash(){return crypto.createHash('sha256').update(bytes()).digest('hex');}
const context={AbortController,setTimeout,clearTimeout,window:{},document:{baseURI:'https://maotong.me/maotongmusic/'},URL,Date,TextDecoder,Uint8Array,crypto:crypto.webcrypto,
 fetch:async(url,options)=>{requests.push({url,options});assert(!url.endsWith('/data.json'));
  if(url.includes('current.json'))return {ok:!broken,json:async()=>({schema_version:1,revision:hash(),key:invalidKey?'../private.json':`website/releases/${hash()}.json`,score_count:bundle.scores.length,document_count:0})};
  return {ok:true,arrayBuffer:async()=>tamper?new TextEncoder().encode('wrong bytes').buffer:bytes().buffer};}};
vm.createContext(context);vm.runInContext(fs.readFileSync('js/catalog-source.js','utf8'),context);
(async()=>{
 const source=context.window.WebsiteCatalog,config={catalogSource:{manifestUrl:'https://scores.maotong.me/website/current.json'}};
 assert.equal(await source.load({}),null);
 assert.equal((await source.load(config)).scores.length,1);
 assert.equal(requests[0].options.cache,'no-store');assert.equal(requests[1].options.cache,'force-cache');
 bundle.scores=[];assert.equal((await source.load(config)).scores.length,0);
 broken=true;await assert.rejects(source.load(config),/暂时无法/);broken=false;
 tamper=true;await assert.rejects(source.load(config),/完整性/);tamper=false;
 invalidKey=true;await assert.rejects(source.load(config),/版本无效/);
})().catch(error=>{console.error(error);process.exitCode=1;});
""")

    def test_local_copy_is_read_whole_or_in_parts_and_never_partly(self):
        self.run_js(r"""
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
let files={};const calls=[];
const context={window:{},URL,Date,fetch:async(url,options)=>{calls.push(url);assert.equal(options.cache,'no-cache');
  return {ok:url in files,json:async()=>files[url]};}};
vm.createContext(context);vm.runInContext(fs.readFileSync('js/catalog-source.js','utf8'),context);
const load=context.window.WebsiteCatalog.loadLocal,same=(a,b)=>assert.equal(JSON.stringify(a),JSON.stringify(b));
const evaluate=code=>vm.runInContext(code,context);
(async()=>{
 files={'data.json':evaluate('[{id:1}]')};same(await load(),[{id:1}]);
 const index=evaluate('({schema_version:1,score_count:3,parts:["data/scores-001.json","data/scores-002.json"]})');
 files={'../data.json':index,'../data/scores-001.json':evaluate('[{id:3},{id:2}]'),'../data/scores-002.json':evaluate('[{id:1}]')};
 same(await load('../'),[{id:3},{id:2},{id:1}]);
 index.score_count=4;await assert.rejects(load('../'),/不完整/);index.score_count=3;
 delete files['../data/scores-002.json'];await assert.rejects(load('../'),/无法读取/);
 index.parts=['https://example.test/data/scores-001.json'];calls.length=0;await assert.rejects(load('../'),/格式无效/);same(calls,['../data.json']);
})().catch(error=>{console.error(error);process.exitCode=1;});
""")

    def test_score_page_does_not_resurrect_static_records_when_live_source_fails(self):
        self.run_js(PRELUDE+r"""
const calls=[];context.console={...console,error(){}};
context.fetch=async url=>{calls.push(url);return {ok:true,json:async()=>({scoreStorage:{baseUrl:'https://scores.maotong.me'},catalogSource:{manifestUrl:'https://scores.maotong.me/website/current.json'}})};};
context.WebsiteCatalog={load:async()=>{throw Error('temporary live outage');}};
evaluate('musicData=[];changeLog=[];');
(async()=>{await context.loadData();assert.deepEqual(calls,['site-config.json']);assert(element('recentList').innerHTML.includes('temporary live outage'));assert.equal(evaluate('musicData.length'),0);})().catch(e=>{console.error(e);process.exitCode=1;});
""")

    def test_search_before_the_list_arrives_waits_and_then_runs(self):
        self.run_js(PRELUDE+r"""
context.console={...console,error(){},warn(){}};
context.fetch=async()=>({ok:true,json:async()=>({catalogSource:{manifestUrl:'https://scores.maotong.me/website/current.json'}})});
const fixture=[{id:1,title:'Winterreise/冬之旅',composer:'Franz Schubert/舒伯特'},{id:2,title:'Aida/阿依达',composer:'Giuseppe Verdi/威尔第'}]
 .map(item=>({...item,category:'艺术歌曲',filename:'fixture.pdf'}));
let release,fail;
context.WebsiteCatalog={load:()=>new Promise((resolve,reject)=>{release=()=>resolve({scores:fixture,logs:[]});fail=()=>reject(Error('offline'));})};
const settle=()=>new Promise(resolve=>setTimeout(resolve,5));
const search=text=>{element('searchInput').value=text;context.performSearch();};
location.href='https://example.test/library/?composer=franz-schubert';
evaluate('musicData=[];changeLog=[];');
(async()=>{
 let loading=context.loadData();await settle();
 search('冬之旅');
 assert.equal(element('filteredCount').innerText,'正在加载…');
 assert.match(element('noResult').innerHTML,/正在加载乐谱目录/);assert.doesNotMatch(element('noResult').innerHTML,/暂无相关/);
 assert.match(location.href,/composer=franz-schubert/,'a shared link survives a search made while waiting');
 fail();await loading;
 assert.equal(element('filteredCount').innerText,'未加载');
 assert.match(element('noResult').innerHTML,/没有加载成功/);assert.match(element('noResult').innerHTML,/loadData\(\)/);
 search('<b>冬之旅');assert.doesNotMatch(element('noResult').innerHTML,/暂无相关|<b>/);
 search('冬之旅');
 loading=context.loadData();await settle();assert.match(element('noResult').innerHTML,/正在加载乐谱目录/);
 release();await loading;
 assert.equal(element('searchInput').value,'冬之旅');assert.equal(evaluate('filters.search'),'冬之旅');
 assert.equal(element('filteredCount').innerText,'1 份乐谱资料');assert.equal(element('noResult').style.display,'none');
 search('不存在的作品');assert.match(element('noResult').innerHTML,/没有找到|暂无相关/);
})().catch(e=>{console.error(e);process.exitCode=1;});
""")

if __name__=='__main__':unittest.main()
