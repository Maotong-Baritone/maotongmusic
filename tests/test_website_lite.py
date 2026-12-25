import json
import shutil
import subprocess
import tempfile
import unittest
import uuid
from pathlib import Path
from types import SimpleNamespace

import website_lite
import website_sync

ROOT = Path(__file__).resolve().parents[1]


def score(number, **extra):
    identifier = str(uuid.uuid5(uuid.NAMESPACE_URL, f'score-{number}'))
    return dict(dict(id=1000 + number, public_id=identifier, title=f'Song {number}', composer='Franz Schubert/舒伯特', work='',
                     category='艺术歌曲', language='德语', filename=f'艺术歌曲/{identifier}.pdf', has_lyrics=False,
                     storage_key=f'scores/{identifier[:2]}/{identifier}.pdf', storage_sha256='a' * 64,
                     description=f'来源：https://example.org/{number}\n海涅诗，第{number}首。\nPDF 共 3 页。'), **extra)


def bundle(rows):
    return dict(schema_version=1, scores=rows, logs=[dict(date='2026-12-25')], lyrics={'1': dict(translation='译文')},
                literature=dict(documents=[]))


class WebsiteLiteTest(unittest.TestCase):
    def test_search_text_keeps_poets_and_drops_provenance(self):
        self.assertEqual(website_lite.search_text(score(7)['description']), '海涅诗，第7首')
        self.assertEqual(website_lite.search_text(None), '')

    def test_list_omits_details_and_keeps_an_unusual_storage_key(self):
        row = website_lite.list_row(score(1, storage_key='scores/other.pdf'))
        self.assertEqual(row['storage_key'], 'scores/other.pdf')
        self.assertFalse({'description', 'storage_sha256', 'filename', 'public_id', 'work', 'has_lyrics'} & set(row))
        self.assertNotIn('storage_key', website_lite.list_row(score(1)))

    def test_adding_or_removing_one_score_reuses_most_pieces(self):
        rows = [score(n) for n in range(6000)]
        before = set(website_lite.build(bundle(rows))[1])
        for changed in ([score(9001)] + rows, rows[:2500] + rows[2501:]):
            after = set(website_lite.build(bundle(changed))[1])
            self.assertLess(len(after - before), len(after) / 2)

    def test_publishing_uploads_only_new_pieces_and_verifies_each(self):
        uploads, verified = [], []
        target = SimpleNamespace(bucket='b', client=SimpleNamespace(put_object=lambda **call: uploads.append(call['Key'])))
        files = website_lite.build(bundle([score(n) for n in range(3)]))[1]
        old = sorted(files)[:2]
        website_sync.publish_lite(target, files, dict(lite_files=old), 'https://x', lambda url, content: verified.append(url))
        self.assertEqual(sorted(uploads), sorted(set(files) - set(old)))
        self.assertEqual(sorted(verified), sorted('https://x/' + key for key in uploads))

    @unittest.skipUnless(shutil.which('node'), 'Node.js required')
    def test_page_reads_the_list_first_and_restores_every_field_on_demand(self):
        rows = [score(n) for n in range(1203)]
        rows[5]['bilingual_title'] = dict(original_title='Song 5', title_zh='歌', translation_status='provisional',
                                          translation_sources=[dict(label='x', url='https://example.org')], source_title='Old 5')
        source = bundle(rows)
        entry, files = website_lite.build(source)
        with tempfile.TemporaryDirectory() as folder:
            data = Path(folder, 'data.json')
            data.write_text(json.dumps(dict(entry=entry, full=source, files={k: v.decode() for k, v in files.items()})), encoding='utf-8')
            result = subprocess.run(['node', '-e', NODE_CHECK, str(data)], cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)


NODE_CHECK = r"""
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),crypto=require('node:crypto');
const {entry,full,files}=JSON.parse(fs.readFileSync(process.argv[1],'utf8'));
const fullBytes=new TextEncoder().encode(JSON.stringify(full)),revision=crypto.createHash('sha256').update(fullBytes).digest('hex');
let requests=[],missing=null;
const context={AbortController,setTimeout,clearTimeout,window:{},document:{baseURI:'https://maotong.me/maotongmusic/'},URL,Date,TextDecoder,Uint8Array,atob,console:{warn(){}},crypto:crypto.webcrypto,
 fetch:async url=>{const key=new URL(url).pathname.slice(1);requests.push(key);
  if(key==='website/current.json')return {ok:true,json:async()=>({schema_version:1,revision,key:`website/releases/${revision}.json`,score_count:full.scores.length,document_count:0,lite:entry})};
  if(key===`website/releases/${revision}.json`)return {ok:true,arrayBuffer:async()=>fullBytes.buffer};
  if(key===missing||!files[key])return {ok:false};
  return {ok:true,arrayBuffer:async()=>new TextEncoder().encode(files[key]).buffer};}};
vm.createContext(context);vm.runInContext(fs.readFileSync('js/catalog-source.js','utf8'),context);
const plain=value=>JSON.parse(JSON.stringify(value));
(async()=>{
 const load=parts=>context.window.WebsiteCatalog.load({catalogSource:{manifestUrl:'https://scores.maotong.me/website/current.json'}},parts&&{parts});
 const data=await load(['scores','logs']);
 assert.equal(requests.length,1+entry.scores.length+1);assert(!requests.some(key=>key.includes('releases')));
 assert.deepEqual(plain(data.scores.map(row=>row.public_id)),full.scores.map(row=>row.public_id));
 assert(data.scores.every(row=>row.filename.endsWith('.pdf')&&row.description===undefined));
 await data.loadSearchText();assert.equal(data.scores[1202].search_text,'海涅诗，第1202首');
 for(const index of [0,5,99,100,1202]){const row=data.scores[index];assert(data.needsDetail(row));await data.loadDetail(row);assert(!data.needsDetail(row));
  assert.equal(row.description,full.scores[index].description);assert.deepEqual(plain(row.bilingual_title??null),full.scores[index].bilingual_title??null);}
 assert.equal((await data.loadLyrics())['1'].translation,'译文');
 requests=[];assert.deepEqual(plain((await load(['literature'])).literature),full.literature);assert.equal(requests.length,2);
 missing=`website/lite/${entry.scores[0].h}.json`;requests=[];
 const fallback=await load(['scores']);assert.equal(fallback.scores.length,1203);assert.equal(fallback.scores[3].description,full.scores[3].description);
 assert(requests.at(-1).includes('releases'));
})().catch(error=>{console.error(error);process.exitCode=1;});
"""

if __name__ == '__main__':
    unittest.main()
