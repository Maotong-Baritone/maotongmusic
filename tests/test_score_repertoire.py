"""Score library × vocal repertoire V0.2: reverse index, work-tag filter, collections and page wiring.

Formal relations come from repertoire/data/ and data.json. Collection scenarios use the fictional
tests/fixtures/repertoire/collections.json only.
Run: python -m unittest tests.test_score_repertoire -v
"""

import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/repertoire/collections.json"

CORE_PRELUDE = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
globalThis.RepertoireCore = require(path.resolve('repertoire/repertoire-core.js'));
const C = globalThis.RepertoireCore;
const SR = require(path.resolve('js/score-repertoire.js'));
const read = name => JSON.parse(fs.readFileSync('repertoire/data/' + name + '.json', 'utf8'));
const formalAll = {works: read('works').works, versions: read('versions').versions,
    composers: read('composers').composers, tags: read('tags')};
// The V0.2 acceptance table is written against the six V0.1 samples; tag batches are checked on formalAll.
const SAMPLE = new Set(['rep-0001', 'rep-0002', 'rep-0003', 'rep-0004', 'rep-0005', 'rep-0006']);
// Editions a tag batch added to a sample later (the d minor Après un rêve) stay out of the V0.1 counts.
const LATER = new Set(['rep-0003-v3']);
// A sample later hung under a batch's cycle (rep-0005 under Songs of Travel) keeps its V0.1 shape here.
const formal = {...formalAll, works: formalAll.works.filter(w => SAMPLE.has(w.id)).map(w => SAMPLE.has(w.parent_id) || !w.parent_id ? w : {...w, parent_id: null}),
    versions: formalAll.versions.filter(v => SAMPLE.has(v.work_id) && !LATER.has(v.id))};
const fixture = JSON.parse(fs.readFileSync('tests/fixtures/repertoire/collections.json', 'utf8'));
const clone = value => JSON.parse(JSON.stringify(value));
const rows = JSON.parse(fs.readFileSync('data.json', 'utf8'));
const people = (() => {
  const ctx = {console, URL, URLSearchParams}; ctx.window = ctx; vm.createContext(ctx);
  vm.runInContext(fs.readFileSync('js/composer-index.js', 'utf8'), ctx);
  return ctx.ComposerIndex.build(rows);
})();
const L = SR.build(formal, rows, raw => people.idsFor(raw));
const titles = items => items.map(item => item.title);
const run = (tags, mode, items) => SR.filterScores(L, items || rows, tags, mode);
const U = n => '00000000-0000-4000-8000-0000000000c' + n;
const F = data => SR.build(data || fixture, fixture.catalog);
"""

PAGE_PRELUDE = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const elements = new Map();
function element(id) {
  if (!elements.has(id)) elements.set(id, {id, value:'', innerHTML:'', innerText:'', textContent:'', hidden:false, style:{}, dataset:{},
    classList:{add(){},remove(){},toggle(){},contains(){return false;}},
    attributes:{},setAttribute(name,value){this.attributes[name]=value;},removeAttribute(name){delete this.attributes[name];},
    scrollIntoView(){},addEventListener(){},replaceChildren(){},querySelector(){return null;},querySelectorAll(){return [];}});
  return elements.get(id);
}
element('languageSelect').value='all'; element('sortSelect').value='relevance';
const location = {href:'https://example.test/library/index.html', get search(){return new URL(this.href).search;}};
const history = {state:null, entries:[],
  replaceState(state,unused,url){this.state=state;location.href=new URL(url,location.href).href;},
  pushState(state,unused,url){this.entries.push({state:this.state,url:location.href});this.state=state;location.href=new URL(url,location.href).href;}};
const context = {URL,URLSearchParams,console,Map,Set,Option:class{},location,history,
  document:{title:'曲库',getElementById:element,querySelectorAll(){return[];},querySelector(){return null;},addEventListener(){}},
  localStorage:{getItem(){return null;},setItem(){},removeItem(){}},
  addEventListener(){}, matchMedia(){return {matches:false};},
  bootstrap:{Modal:{getInstance(){return null;},getOrCreateInstance(){return {hide(){},show(){}};}}}};
context.window=context;
vm.createContext(context);
for (const file of ['js/composer-index.js','repertoire/repertoire-core.js','js/score-repertoire.js','js/app.js'])
  vm.runInContext(fs.readFileSync(file,'utf8'),context);
const read = name => JSON.parse(fs.readFileSync('repertoire/data/' + name + '.json', 'utf8'));
// Page cases count the six V0.1 samples only, as in the V0.2 acceptance table.
const SAMPLE = new Set(['rep-0001', 'rep-0002', 'rep-0003', 'rep-0004', 'rep-0005', 'rep-0006']);
// Editions a tag batch added to a sample later (the d minor Après un rêve) stay out of the V0.1 counts.
const LATER = new Set(['rep-0003-v3']);
context.formal = {works: read('works').works.filter(w => SAMPLE.has(w.id)).map(w => SAMPLE.has(w.parent_id) || !w.parent_id ? w : {...w, parent_id: null}), versions: read('versions').versions.filter(v => SAMPLE.has(v.work_id) && !LATER.has(v.id)),
  composers: read('composers').composers, tags: read('tags')};
context.catalog = JSON.parse(fs.readFileSync('data.json','utf8'));
function evaluate(source){return vm.runInContext(source,context);}
evaluate('musicData=catalog;initComposerDirectory(musicData);');
const count = () => Number(element('filteredCount').innerText.split(' ')[0]);
const ready = () => evaluate(`scoreRepertoire=ScoreRepertoire.build(formal,musicData,composerIdsFor);scoreRepertoireState='ready';`);
"""


def node(test, prelude, script):
    result = subprocess.run(["node", "-e", prelude + script], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    test.assertEqual(result.returncode, 0, result.stderr or result.stdout)


@unittest.skipUnless(shutil.which("node"), "requires Node.js")
class ScoreReverseIndexTest(unittest.TestCase):
    def js(self, script):
        node(self, CORE_PRELUDE, script)

    def test_formal_relations_and_acceptance_table(self):
        self.js(r"""
assert.equal(L.scoreCount, 15);
assert.equal(L.workCount, 6);
const french = rows.filter(r => r.language === '法语');
const cases = [
  [['tag-flowers'], 'all', null, 3], [['tag-longing'], 'all', null, 3],
  [['tag-flowers', 'tag-longing'], 'all', null, 1], [['tag-flowers', 'tag-longing'], 'any', null, 5],
  [['tag-longing'], 'all', french, 2], [['tag-emergence-english-pastoralism', 'tag-walking'], 'all', null, 1],
  [['tag-late-romanticism'], 'all', null, 2], [['tag-post-wagnerianism'], 'all', null, 0]];
for (const [tags, mode, items, n] of cases) assert.equal(run(tags, mode, items).items.length, n, tags.join('+') + ' ' + mode);
assert.deepEqual(new Set(run(['tag-flowers', 'tag-longing'], 'all').items.map(r => r.public_id)), new Set(['6c16e1ac-815b-57c1-9913-a999df3fe2fd']));
assert(titles(run(['tag-emergence-english-pastoralism', 'tag-walking'], 'all').items)[0].includes('vagabond'));
assert(titles(run(['tag-late-romanticism'], 'all').items)[0].includes('Весенние воды'));
// Post-Wagnerianism stays in the vocabulary but is not offered by the score library.
assert(L.index.tags.has('tag-post-wagnerianism'));
const offered = SR.tagOptions(L).flatMap(g => g.tags.map(t => t.id));
assert(!offered.includes('tag-post-wagnerianism'));
assert(offered.includes('tag-emergence-english-pastoralism'));
const styles = SR.tagOptions(L).find(g => g.category.id === 'styles');
assert.equal(styles.category.name_zh, '音乐风格与流派');
// Unknown tag IDs never match, in either mode.
assert.equal(run(['tag-nope'], 'any').items.length, 0);
assert.equal(run(['tag-nope', 'tag-flowers'], 'all').items.length, 0);
assert.equal(run(['tag-nope', 'tag-flowers'], 'any').items.length, 3);
""")

    def test_two_keys_share_one_set_of_tags(self):
        self.js(r"""
const F1 = '33690a6f-d550-5c1b-82b3-a52a12362a97', E1 = 'cdf5f4ee-0878-52b5-bd38-b0e02fe38da0';
const [a] = SR.linksFor(L, F1), [b] = SR.linksFor(L, E1);
assert.equal(a.work, b.work);
assert.equal(a.work.id, 'rep-0003');
assert.deepEqual([a.version.id, b.version.id], ['rep-0003-v1', 'rep-0003-v2']);
assert.deepEqual(a.work.tagLinks.map(l => l.tag_id).sort(), ['tag-dream', 'tag-french-melodie', 'tag-longing', 'tag-love']);
// Changing the work's tags changes both editions; each still points at its own PDF.
const data = clone(formal);
data.works.find(w => w.id === 'rep-0003').tags.push({tag_id: 'tag-spring', weight: 'secondary'});
const L2 = SR.build(data, rows, raw => people.idsFor(raw));
const spring = SR.filterScores(L2, rows, ['tag-spring'], 'all').items.map(r => r.public_id);
assert(spring.includes(F1) && spring.includes(E1));
assert.notEqual(SR.linksFor(L2, F1)[0].version.id, SR.linksFor(L2, E1)[0].version.id);
// Scores without a relation are untouched.
const unlinked = rows.find(r => !SR.linksFor(L, r.public_id).length);
assert.deepEqual(SR.linksFor(L, unlinked.public_id), []);
assert.equal(L.byScore.size, 15);
""")

    def test_tag_counts_are_distinct_scores_and_search_covers_names(self):
        self.js(r"""
const counts = Object.fromEntries(SR.tagOptions(L).flatMap(g => g.tags.map(t => [t.id, t.count])));
assert.equal(counts['tag-longing'], 3);
assert.equal(counts['tag-flowers'], 3);
assert.equal(counts['tag-dream'], 2);
const pastoral = SR.tagOptions(L).flatMap(g => g.tags.map(t => [t, g.category])).find(([t]) => t.id === 'tag-emergence-english-pastoralism');
for (const q of ['英国田园乐派', 'English Pastoralism', 'english pastoral', '音乐风格']) assert(SR.tagMatchesQuery(pastoral[0], pastoral[1], q), q);
assert(!SR.tagMatchesQuery(pastoral[0], pastoral[1], 'Après un rêve'));
""")

    def test_caccini_editions_and_contained_songs(self):
        self.js(r"""
const A = SR.build(formalAll, rows, raw => people.idsFor(raw));
const songs = [...A.index.works.values()].filter(w => ['rep-0227', 'rep-0250'].includes(w.parent_id));
for (const [book, count] of [['rep-0227', 23], ['rep-0250', 29]]) {
    const children = songs.filter(w => w.parent_id === book).sort((a,b) => a.sequence - b.sequence);
    assert.deepEqual(children.map(w => w.sequence), Array.from({length:count}, (_,i) => i+1));
    assert(children.every(w => w.scoreLinks.length && w.expandedTags.has('tag-basso-continuo')));
}
const amarilli = A.index.works.get('rep-0001');
assert.equal(amarilli.parent_id, 'rep-0227');
assert.equal(amarilli.sequence, 8);
const finale = A.index.works.get('rep-0239');
assert.deepEqual(finale.scoreLinks.map(x => x.role).sort(), ['contained', 'excerpt']);
const third = A.index.works.get('rep-0253');
assert.deepEqual(third.scoreLinks.map(x => x.role).sort(), ['excerpt', 'standalone']);
assert.match(third.scoreLinks.find(x => x.role === 'excerpt').row.title, /样张.*第 1 页.*共 4 页/);
assert.match(third.scoreLinks.find(x => x.role === 'standalone').row.title, /DVG/);
const editions = A.index.works.get('rep-0233').scoreLinks.filter(x => x.role === 'standalone');
assert(editions.some(x => x.row.title.includes('原调版')));
assert(editions.some(x => x.row.title.includes('降全音版')));
const bookId = A.index.works.get('rep-0227').scoreLinks[0].public_id;
assert.deepEqual(SR.linksFor(A, bookId).map(x => x.role).sort(), ['complete', ...Array(23).fill('contained')]);
const matches = SR.filterScores(A, rows, ['tag-early-italian-baroque','tag-basso-continuo'], 'all').items;
const ids = new Set(matches.map(s => s.public_id));
assert(songs.every(w => w.scoreLinks.every(s => ids.has(s.public_id))));
assert(!ids.has('10621410-3538-5b95-977e-85e40f5b03c5')); // Vavilov
""")

    def test_tag_batches_reach_the_score_library(self):
        self.js(r"""
const A = SR.build(formalAll, rows, raw => people.idsFor(raw));
const listed = new Set([...formalAll.versions.flatMap(v => v.scores), ...formalAll.works.flatMap(w => w.scores || [])].map(s => s.public_id));
assert.equal(A.scoreCount, listed.size);
assert([...A.index.works.values()].flatMap(w => w.scoreLinks).every(l => l.status === 'available'));
// A complete Dichterliebe PDF carries the set itself and all sixteen songs.
const SET = '2e34f304-c4d0-5c1e-948c-d5e62097c8cf', GROLLE = 'edc6aecc-f77b-5a3a-9096-b33883603fe8';
assert.deepEqual(SR.linksFor(A, SET).map(l => l.role).sort(), ['complete', ...Array(16).fill('contained')].sort());
// A song's tag reaches its own score and the complete set that contains it.
const pick = (lookup, tags) => SR.filterScores(lookup, rows, tags, 'all').items.map(r => r.public_id);
const irony = pick(A, ['tag-irony']);
assert(irony.includes(GROLLE) && irony.includes(SET));
// Batch tags add to what the samples already matched; they never take a sample score away.
const before = pick(L, ['tag-flowers']), after = pick(A, ['tag-flowers']);
assert(before.every(id => after.includes(id)) && after.length > before.length);
""")

    def test_url_state_round_trip(self):
        self.js(r"""
assert.equal(run([], 'all').items.length, rows.length);
const many = Array.from({length: 25}, (_, i) => 'example-' + i);
assert.deepEqual(SR.parseTagState('?tags=' + many.join(',')).tags, many);
assert.deepEqual(SR.parseTagState('?tags=tag-flowers,tag-longing&tag_mode=any'), {tags: ['tag-flowers', 'tag-longing'], tagMode: 'any'});
assert.deepEqual(SR.parseTagState('?tags=tag-flowers&tags=tag-flowers'), {tags: ['tag-flowers'], tagMode: 'all'});
const url = SR.writeTagState(new URL('https://x.test/?composer=a&score=b#mainContentArea'), ['tag-a'], 'all');
assert.equal(url.search, '?composer=a&score=b&tags=tag-a');
assert.equal(url.hash, '#mainContentArea');
assert.equal(SR.writeTagState(url, [], 'any').searchParams.has('tags'), false);
""")


@unittest.skipUnless(shutil.which("node"), "requires Node.js")
class CollectionFixtureTest(unittest.TestCase):
    def js(self, script):
        node(self, CORE_PRELUDE, script)

    def test_fixture_validates_and_keeps_only_verified_links(self):
        self.js(r"""
assert.deepEqual(C.validate(fixture), []);
const X = F();
assert.deepEqual([...X.byScore.keys()].sort(), [U(1), U(2), U(3)]);
const statuses = Object.fromEntries([...X.index.works.values()].flatMap(w => w.scoreLinks.map(s => [w.id, s.status])));
assert.equal(statuses['cw-d'], 'mismatch');   // wrong catalogue number: Op. 9 No. 1 is not in Op. 8
assert.equal(statuses['cw-e'], 'mismatch');   // wrong composer
assert.equal(statuses['cw-f'], 'missing');    // delisted: not in the catalogue
assert.equal(statuses['cw-g'], 'missing');    // duplicate public_id in the catalogue
assert.equal(statuses['cw-h'], 'mismatch');   // multi-composer collection cannot be confirmed
// Without a catalogue nothing is verified, so nothing is linked.
assert.equal(SR.build(fixture, null).scoreCount, 0);
""")

    def test_collection_numbers_and_multiple_composers(self):
        self.js(r"""
const status = (number, composer = 'Clara Beispiel') => {
    const data = clone(fixture);
    data.works.find(w => w.id === 'cw-a').catalog_number = number;
    data.catalog[0].composer = composer;
    return SR.build(data, data.catalog).index.works.get('cw-a').scoreLinks[0].status;
};
assert.equal(status('Op. 3 No. 1'), 'available');
assert.equal(status('Op. 30 No. 1'), 'mismatch');
assert.equal(status('Op. 3a No. 1'), 'mismatch');
assert.equal(status('Op. 3 No. 1', 'Clara Beispiel、Bruno Probe'), 'mismatch');
const data = clone(fixture);
data.catalog[0].title = 'Gartenbilder, Op. 3a';
const lookup = SR.build(data, data.catalog);
assert.deepEqual(SR.linksFor(lookup, U(1)), []);
""")

    def test_collection_tags_are_judged_per_work(self):
        self.js(r"""
const X = F();
const pick = (tags, mode) => SR.filterScores(X, fixture.catalog, tags, mode);
const both = pick(['c-flowers', 'c-longing'], 'all');
assert.deepEqual(both.items.map(r => r.public_id), [U(2), U(3)]);     // 夜歌 has both itself; the collection does not
const any = pick(['c-rose', 'c-longing'], 'any');
assert.deepEqual(any.items.map(r => r.public_id), [U(1), U(2), U(3)]);
assert.deepEqual(any.matches.get(U(1)).map(l => l.work.id), ['cw-a', 'cw-b']);
assert.equal(pick(['c-rose', 'c-longing'], 'all').items.length, 0);
const flowers = pick(['c-flowers'], 'all');                        // parent tag finds 甲 through 玫瑰
assert.deepEqual(flowers.matches.get(U(1)).map(l => l.work.id), ['cw-a']);
assert.equal(flowers.items.filter(r => r.public_id === U(1)).length, 1);
const night = pick(['c-night'], 'all');                             // the set's own tag
assert.deepEqual(night.matches.get(U(1)).map(l => [l.work.id, l.role]), [['cw-set', 'complete']]);
const links = SR.linksFor(X, U(1));
assert.deepEqual(links.map(l => [l.work.id, l.role, l.page_start, l.page_end]),
  [['cw-set', 'complete', null, null], ['cw-a', 'contained', 2, 3], ['cw-b', 'contained', 4, null]]);
assert.equal(C.pageLabel(links[1]), 'PDF 第 2–3 页');
assert.equal(C.pageLabel(links[2]), 'PDF 第 4 页');
const counts = Object.fromEntries(SR.tagOptions(X).flatMap(g => g.tags.map(t => [t.id, t.count])));
assert.equal(counts['c-flowers'], 3);
assert.equal(counts['c-longing'], 3);
assert.equal(counts['c-unused'], undefined);
""")

    def test_invalid_relations_are_rejected(self):
        self.js(r"""
const bad = (edit, pattern) => {
  const data = clone(fixture); edit(data);
  const errors = C.validate(data);
  assert(errors.some(e => pattern.test(e)), pattern + ' not in ' + errors.join(' | '));
  assert.throws(() => SR.build(data, fixture.catalog), /未通过校验/);
};
const a = data => data.works.find(w => w.id === 'cw-a').scores[0];
bad(d => { a(d).page_start = 0; }, /起始页须为正整数/);
bad(d => { a(d).page_start = 2.5; }, /起始页须为正整数/);
bad(d => { a(d).page_end = 1; }, /结束页不能小于起始页/);
bad(d => { delete a(d).page_start; }, /有结束页但缺少起始页/);
bad(d => { a(d).page_end = '3'; }, /结束页须为正整数/);
bad(d => { a(d).role = 'standalone'; }, /须标为 contained/);
bad(d => { d.works.find(w => w.id === 'cw-a').scores.push({public_id: U(1), role: 'contained'}); }, /谱件重复/);
bad(d => { a(d).public_id = 'not-a-uuid'; }, /public_id 无效/);
bad(d => { a(d).role = 'bundled'; }, /未知谱件类型/);
bad(d => { a(d).role = 'constructor'; }, /未知谱件类型/);
""")

    def test_fixture_names_stay_out_of_formal_data(self):
        formal = "".join((ROOT / "repertoire/data" / f"{n}.json").read_text(encoding="utf-8")
                         for n in ("works", "versions", "composers", "tags"))
        fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
        for value in [c["name"] for c in fixture["composers"]] + [w["title_original"] for w in fixture["works"]]:
            self.assertNotIn(value, formal)
        self.assertNotIn("00000000-0000-4000-8000", formal)

    def test_formal_contained_links_point_at_their_own_complete_set(self):
        sys.path.insert(0, str(ROOT / "tools"))
        import repertoire_batch as rb
        rows = {r["public_id"]: r for r in json.loads((ROOT / "data.json").read_text(encoding="utf-8"))}
        works = {w["id"]: w for w in json.loads((ROOT / "repertoire/data/works.json").read_text(encoding="utf-8"))["works"]}
        for work in works.values():
            for score in work.get("scores", []):
                if score.get("role") != "contained":
                    continue
                if "page_start" in score:  # read off the file: checked in the next test
                    continue
                with self.subTest(work=work["id"], score=score["public_id"]):
                    parent = works[work["parent_id"]]
                    self.assertIn(score["public_id"], {s["public_id"] for s in parent["scores"] if s.get("role") == "complete"})
                    if work.get("catalog_number"):
                        # Op. 48 No. 7 in Op. 48; D. 957 No. 4 and D. 965A in 「D. 957、D. 965A」.
                        self.assertTrue(rb.nests(work["catalog_number"], parent.get("catalog_number")),
                                        (work.get("catalog_number"), parent.get("catalog_number")))
                    else:
                        # Without a number of its own (Histoires naturelles, M. 50 numbers only the set), the complete
                        # score's own track list names the song at its place.
                        listed = {(n, rb.title_key(rb.track_title(t)[0]))
                                  for n, t in rb.contents(rows[score["public_id"]]["description"])}
                        self.assertIn((work["sequence"], rb.title_key(work["title_original"])), listed)

    def test_formal_page_ranges_fit_their_file_and_do_not_overlap(self):
        # A part volume or an anthology may hold a song too, once its PDF pages have been read off the file.
        rows = {r["public_id"]: r for r in json.loads((ROOT / "data.json").read_text(encoding="utf-8"))}
        works = {w["id"]: w for w in json.loads((ROOT / "repertoire/data/works.json").read_text(encoding="utf-8"))["works"]}
        versions = json.loads((ROOT / "repertoire/data/versions.json").read_text(encoding="utf-8"))["versions"]
        self.assertFalse([v["id"] for v in versions for s in v["scores"] if "page_start" in s])
        plain = lambda text: re.sub(r"[\W_]+", "", text).lower()
        anthologies = {"fb03956d-a087-5e28-998c-b8e679027042",  # Album for Mandssang
                       "7fce6eff-bd12-508e-9e2a-7d4fdf0fc29d",  # Romancer og Sange
                       "86e3f915-9bd5-595a-a260-46bf9bbb9940",  # Bacchi Ordenskapitel samt Fredmans Testamente
                       "b742399a-df6c-5dfd-965e-82727ecaad02",  # Soprano Album
                       "76a5e738-1bbe-5e6a-8cfc-afaaae31bc0a",  # Chansons de France pour les petits Français
                       "21a96118-d4ba-549b-a97e-befd562aa733",  # Chansons et rondes enfantines
                       "7cf2e062-12a8-5cd0-98c2-6bd26642693d",  # The Masque of Comus
                       "ec47ef6d-75fb-5bab-8b39-a76b13845c5f",  # Lyra Britannica
                       "b1f57268-501c-5902-9c21-403f6b2042fa",  # Song Album: 17 Songs for Alto or Baritone
                       "db613a20-c41f-594e-8fdc-c744b662e0ab",  # When Little Boys Sing
                       "f693a77e-b896-5e14-a014-8107698c6e87",  # Folk-Songs from Various Counties
                       "e4b419f5-3605-5d64-8ea5-8cad59869e22",  # Sea Tangle: Some More Songs of the Hebrides
                       "456110c5-abdb-5bf0-a86d-0b4735476f9f",  # Mendelssohn's part songs from eight sets
                       "25ea3404-49c1-5136-b618-1d91bd088c51",  # the two volumes of Thomson's Irish airs, numbered apart from WoO 152 to 154
                       "7114594a-9418-5b4d-b6f1-8acfa2ad651e",
                       "37966531-8515-595c-9220-3f16ee4850c2",  # Mendelssohn's complete songs, low and high
                       "8bcb1e64-7531-5e94-b432-65189f3154de",
                       "d37473cf-45f8-5fb3-80de-74634751da10",  # and his two-part songs, from several sets
                       "1e0e405f-927e-56e3-be31-26dad3e4d620",  # Weber songs chosen by Peters
                       "150c235b-b7e7-5c32-803f-f3825f6bb190",  # three separate Humperdinck songs under one cover
                       "b52fa6fb-d87c-5637-a8ea-93a029ffbe79",  # Arkwright's choice of six Purcell songs
                       "ac5a7b72-c4c4-560b-b2cd-5abe0a5a08a3",  # Ditson's twelve Debussy songs, drawn from several sets
                       "dde0c43a-032e-5b03-93d6-9a96c6d74704",  # and the Boston Music Company's album of them
                       "d99c92a9-7882-51fc-9b50-a2f894c100d6",  # Litolff album of 32 songs under Mozart's name
                       "e80cfe51-ed52-581e-bb44-8096d4ccd426",  # first volume of the old Scottish songs arranged by Haydn
                       "e6b13fb9-61e7-5214-8e71-b3b435a4935e",  # Le promenoir des deux amants: No. 1 also belongs to Trois chansons de France
                       "76e3fcca-4e7c-5ebb-99c4-809773036e64",  # Fifty Songs by Hugo Wolf, drawn from many sets
                       "795e3b46-dcda-5c83-8ce0-bd938038db89",  # Duparc's thirteen Mélodies, no set of the composer's own
                       "f25554c6-3a36-5126-a532-37ee46b55476",  # Grieg's sixty selected songs, drawn from many sets
                       "388447d3-4019-56cd-b2fe-705fc424076e",
                       "bb3bffca-8f68-509e-83de-cb1a1b3f7dc6",
                       "9169e81e-b413-5522-ada5-f0548fec1223",
                       "9bd5eed8-2c1d-5797-88b4-90283a5abf43",
                       "5372f026-d868-555a-bcea-521709944984",
                       "7b55443e-8a7f-549c-b822-86a9170e323c",
                       "fb9635e6-69b8-5367-a8e8-eba30e4a185b",
                       "2ef03757-d87d-5d2a-9d3f-c4e0847e9cfa",
                       "4b6b3cc7-4e6b-59a3-bf73-0621660ab5a1",
                       "849efea1-4056-54a6-bf16-a139fe5fd0b3",
                       "fda4ce9d-f6fe-5b04-86bd-503001eeeb04",
                       "7e18085a-18d5-51c9-9086-d129ff184886"}  # volumes of the collected Loewe edition
        shared = {"aa1a40b4-9133-573f-9cf7-4b749958b987",  # Dodici canzonette italiane
                  "e56bb3f0-8cdf-58af-a835-4d184267dae5",  # Dodici canoni italiani
                  "9b1dc2a6-9c91-5338-8d69-6c168cde89f1",  # Misa de Requiem
                  "fb03956d-a087-5e28-998c-b8e679027042",  # Album for Mandssang
                  "2df0d379-3847-54b0-85dd-8cbd9f32df7e",  # Fire Sange af Bjørnstjerne Bjørnsons Arne
                  "399a4efd-a7ac-506b-a2af-55803342a29b",  # 24 Romancer og Sange
                  "7fce6eff-bd12-508e-9e2a-7d4fdf0fc29d",  # Romancer og Sange
                  "98dcb4c0-ea0b-5276-b120-086e907ba0de",  # Otte Melodier til Ingemanns Morgensange for Børn
                  "934aaa4a-da89-543d-bc96-bca997ca681c",  # Sei canzoni
                  "f2a85fdf-e57e-5f69-952d-b4c48097172b",  # 24 sånger ur B. C. Rodhes Abc- och läsebok
                  "53a86983-90ae-5638-9cc0-ee57f2904644",  # Alþýðu-sönglög
                  "d2f01ade-95c2-580e-bd5a-ad79ea9d6ac3",  # Alþýðu-sönglög II: 17 íslensk þjóðlög
                  "f6e9f1eb-486c-5a15-bae5-0c3badbf92e5",  # Fünf Gesänge für Männerchor
                  "9668c4d8-8d99-50cd-99ad-c2630810268e",  # Fünf Gesänge für Männerchor
                  "8f88e0f9-408d-5f72-b835-6c76a14b49f0",  # Baldurs Drøm
                  "f2762e39-accf-5200-bd51-0d7f905c259b",  # Erlkönigs Tochter
                  "1f2a7e6d-2033-545d-82c9-4e89dd1dddd7",  # Die Kreuzfahrer
                  "40d1160e-bc34-569f-8f66-4aa1f3d0fd11",  # Reformations-Kantate
                  "5c5be466-5c77-5566-834f-1a159ffe7fdd",  # Kantate ved Hundredaarsfesten for Stavnsbaandets Løsning
                  "209c71bc-e433-50c5-941b-c2cd19d057e3",  # Kyvala
                  "39cec04c-00e9-5d33-a332-160c37af0791",  # Hymnus amoris
                  "0b1e2d0d-4011-532b-ac66-dc2fcdd31c6b",  # Dronning Margrethe
                  "66f8bb88-310b-5eaf-9292-df6012bb343c",  # David och Saul
                  "1240634b-a2aa-5c3a-9447-56c166e4ede6",  # 50 песен русского народа для мужского хора
                  "cc7e89a2-1c71-5eb4-bd9d-31a6713756cd",  # Naše písně
                  "6edf1295-d3d5-5a58-8939-db0fde19ee3d",  # Литургия св. Иоанна Златоуста
                  "1b7c2797-8bd5-56bb-821c-374eedd2b40e",  # Пение церковных служб, выпуск I: Святой Великий пост
                  "d3ae7cae-3ed8-517f-820b-89c5684ba64b",  # Пение церковных служб, выпуск VII: Ирмосы
                  "5217485e-9e15-567e-a26c-bff3ec70f3a0",  # Пение церковных служб, выпуск VIII
                  "21a96118-d4ba-549b-a97e-befd562aa733",  # Chansons et rondes enfantines
                  "fe256274-75b3-5426-a9ba-e6a7e1468add",  # Motets, livre premier
                  "8d0a12fa-9bc1-511f-b156-39d28a06be6c",  # Motets, livre troisième
                  "1a4622f2-3962-54cb-82ac-3a4245b9ef4e",  # The Promised Land
                  "ef1b26d8-33d3-5215-9cb2-8d3f9b3149ef",  # Les saintes Maries de la mer
                  "fa60e03e-814c-55c0-a079-41535acfbdc1",  # Les elfes
                  "6110c0fa-b996-5cf0-ad7c-b41465970d48",  # Balthazar
                  "49b86af0-fb53-5b35-bb73-97e7cc01dee2",  # La gloire de Corneille
                  "3b2a3d60-1307-5a11-b477-4d5e2e223043",  # Caractacus
                  "d5d81681-4c4c-56cc-ba47-4d10815a0f88",  # The Banner of Saint George
                  "00be299c-ed64-59a0-b0dc-f48ef76e008f",  # Job
                  "834cbb66-bff9-523e-b803-2313a23c5683",  # King Saul
                  "df727008-8f1b-572d-8272-60a875d33d97",  # Invocation to Music
                  "f0044929-86bc-51d8-86c8-471c5a100b96",  # L'Allegro ed il Pensieroso
                  "ac517b27-df14-51f7-9a62-f0a5f7a457a4",  # The Lotos-Eaters
                  "92343d0e-fa96-5852-aab6-391f584d6f0d",  # Te Deum
                  "70d6e2c5-7685-58c6-bf9d-f49d41f4d2fd",  # Mass in G major
                  "5c6383e9-1c1c-5416-8149-4c69affd7aa8",  # The Voyage of Maeldune
                  "4bfe4502-cf2f-591b-b135-0a217249e0e7",  # Eden
                  "02109188-0b26-5863-b669-fb2208850c25",  # Scenes from The Song of Hiawatha
                  "f8b9aaf1-51a4-5b68-8861-870035121478",  # Solomon
                  "5bf9cf88-ad31-5c8d-8db2-57a810e329b4",  # The Holy Child
                  "7cf2e062-12a8-5cd0-98c2-6bd26642693d",  # The Masque of Comus
                  "ec47ef6d-75fb-5bab-8b39-a76b13845c5f",  # Lyra Britannica
                  "35d04706-d2c0-5363-b82d-2670b234e395",  # Songs for the Lute, Viol and Voice
                  "7cd54ec8-7c0b-5645-81f7-841868b45bfa",  # Four Songs for Voice and Violin
                  "7d5433d4-e0b7-59b8-979e-d166108d8539",  # In a Persian Garden
                  "08b2c087-d739-597e-a512-b0a4f97291f5",  # Songs from Mother Goose
                  "073e8dd3-bcd8-5490-adb2-8fb0c66c08cf",  # English Folk-Chanteys
                  "7b52ee26-5de7-59de-a502-724901127397",  # Giovanna d'Arco
                  "5d0dd73a-b62f-5f23-ba35-b6b8d28cccce",  # Petite messe solennelle
                  "93758c26-1cbb-5392-ad65-6171c23b6132",  # Messa da Requiem
                  "aa88d82f-eebc-5d07-8f38-0b10ae671fb9",  # Requiem in c-Moll
                  "1403ab46-234e-5a0e-91a5-411e3d3762e1",  # Krönungsmesse in A-Dur
                  "8a9fb63c-1213-559c-8973-fb5984c7e3df",  # Esther
                  "817dd020-5f89-56a3-8d49-fbc6c65c1e31",  # Esther
                  "25664d4e-efe1-52d3-968e-e32c003f0080",  # Jephtha
                  "90fc4299-5d13-5ce9-9124-a4187c48c624",  # Joshua
                  "bff5376c-7b5d-5d78-9ed9-150a978f62c1",  # Judas Maccabaeus
                  "294e2ac8-9cac-54b5-a805-550025697379",  # Samson
                  "7be47cc2-a8a2-51c6-8c17-072bcab37caa",  # Israel in Egypt
                  "f7b77dfe-588e-53c3-aa9d-17ffae36441f",  # Joseph and His Brethren
                  "5f471c3d-3a9b-5fc0-9ae4-8cd86c8b66a5",  # The Choice of Hercules
                  "df07ee41-feac-5d67-a28c-f9416cfe5273",  # Alceste
                  "dc71574a-687d-5eca-a7a2-b0a28d73ab32",  # La Lucrezia
                  "7949df8b-dc3a-539a-8b35-df1ebbe627f5",  # Ode for St. Cecilia's Day
                  "673359e5-2ab8-5f4a-b8f6-7b3ae787691c",  # Requiem
                  "9a7807e9-84ad-5119-aa0d-4a6f5f516693",  # Elias
                  "3bba1442-fd67-58fc-9bfe-495e9c95c467",  # Messe in C-Dur
                  "b25277e3-0cfe-5a79-82f3-7a12f180cd8a",  # Paulus
                  "a2b82b8e-a9db-53cd-9eff-877c3ea01c88",  # Die erste Walpurgisnacht
                  "b392c97d-e6db-5fd7-acbb-25b9851c520d",  # Das Paradies und die Peri
                  "be2299c8-c58e-586f-8832-4b85ff77960f",  # Große Messe in c-Moll
                  "1b58af23-7dc1-5f79-8a4d-744bceb09477",  # Magnificat
                  "e71bfecc-7e29-5708-8c56-b110c47328ec",  # Wachet auf, ruft uns die Stimme
                  "d962d9c2-906e-5e98-bde6-005ab397b8e1",  # Was soll ich aus dir machen, Ephraim
                  "c2f28b27-b580-5c18-b4e3-5da2b7810960",  # Es reifet euch ein schrecklich Ende
                  "456110c5-abdb-5bf0-a86d-0b4735476f9f",  # where several songs start below the last one, as they do
                  "1f8260e0-abfc-57c4-9fa2-fc8b04a04adf",  # in the old complete edition of Op. 50
                  "e7443679-5420-5d55-a649-94ebb8d4099e",  # and of Op. 76,
                  "24a27fee-c501-5fe3-8ff1-e6235e522acc",  # in Fanny Hensel's Gartenlieder
                  "b854992c-629b-530b-94a9-5f7d175887a1",  # and in Schumann's Op. 137,
                  "6f6fb40f-2780-53a2-9552-ba5eba91ad64",  # An die ferne Geliebte runs on without a break,
                  "c80a0a2f-0240-55d8-a0d5-10418d2be444",  # WoO 154 No. 7 begins below the end of No. 6,
                  "37966531-8515-595c-9220-3f16ee4850c2",  # so do Nos. 29 and 51 of the low Mendelssohn volume
                  "1e0e405f-927e-56e3-be31-26dad3e4d620",  # and No. 6 of the Weber volume,
                  "75b73c23-9d4f-5a03-a97a-dea6b500fa87",  # Schumann's Op. 79 begins some songs on the page where the last one ends,
                  "006d48ed-d109-4305-9fb6-fcbbd91372f2",  # WoO 32 prints two songs on a page,
                  "95575014-0080-5706-8e34-c2cad2f8cfa8",  # Op. 38 is scanned two printed pages to a PDF page,
                  "b665c7c4-2c66-53c0-9853-ad5b472fec33",  # one song of these volumes ends on the page where the next begins
                  "ec74046a-851b-5097-be8c-88413a303fb1",
                  "d99c92a9-7882-51fc-9b50-a2f894c100d6",  # so do several songs of the Litolff Mozart album
                  "6cc1aeee-f814-505d-be13-07b75b01d5fe",
                  "122c7ec1-d145-5d5e-99c4-4c099583961a",
                  "8d48bad6-74b9-5ef5-9021-1f8ca2dc37cb",
                  "9a01e390-b359-5eac-a397-d86ba017c885",
                  "325b978c-2794-504c-8d92-81093161f208",
                  "ab2f5cb9-dce1-59ed-a710-d211a724cfc3",
                  "bb3bffca-8f68-509e-83de-cb1a1b3f7dc6",
                  "9bd5eed8-2c1d-5797-88b4-90283a5abf43",
                  "388447d3-4019-56cd-b2fe-705fc424076e",
                  "2ef03757-d87d-5d2a-9d3f-c4e0847e9cfa",
                  "7e18085a-18d5-51c9-9086-d129ff184886"}
        volumes, singles = {}, {}
        for v in versions:
            volumes.setdefault(v["work_id"], set()).update(s["public_id"] for s in v["scores"])
            singles.setdefault(v["work_id"], []).extend(s["public_id"] for s in v["scores"] if s["role"] == "standalone")
        unlisted = {"213ee2f1-3ed0-595a-ba63-e809b96ece49", "473902fc-cf6a-5a0c-9ee6-049c81eafb2a",
                    "78bb6b21-0a0a-52d7-acf4-34252f2b1138"}  # descriptions without a full track list
        held = {}
        for work in works.values():
            for score in work.get("scores", []):
                if "page_start" not in score:
                    continue
                with self.subTest(work=work["id"], score=score["public_id"]):
                    row = rows[score["public_id"]]
                    self.assertEqual(score["role"], "contained")
                    if score["public_id"] not in anthologies:
                        self.assertIn(score["public_id"], {s["public_id"] for s in works[work["parent_id"]]["scores"]}
                                      | volumes.get(work["parent_id"], set()))
                    first, last = score["page_start"], score.get("page_end", score["page_start"])
                    if score["public_id"] not in unlisted and not any(
                            plain(t) in plain(row["description"]) for t in [work["title_original"], *work["aliases"]]):
                        # The volume does not name the song: the song's own file says which of its pages it was cut from.
                        pages = f"第{first}–{last}页按首拆出" if last > first else f"第{first}页按首拆出"
                        self.assertTrue(any(pages in rows[s]["description"] and "score=" + score["public_id"] in rows[s]["description"]
                                            for s in singles.get(work["id"], [])))
                    count = re.search(r"PDF共(\d+)页", row["description"])
                    if count:
                        self.assertLessEqual(last, int(count[1]))
                    held.setdefault(score["public_id"], []).append((first, last))
        self.assertGreaterEqual(len(held), 13)
        for public_id, ranges in held.items():
            ranges.sort()
            with self.subTest(score=public_id):
                gap = 0 if public_id in shared else 1
                self.assertTrue(all(a[1] + gap <= b[0] for a, b in zip(ranges, ranges[1:])), ranges)


@unittest.skipUnless(shutil.which("node"), "requires Node.js")
class ScoreLibraryPageTest(unittest.TestCase):
    def js(self, script):
        node(self, PAGE_PRELUDE, script)

    def test_tag_filter_combines_with_existing_filters_and_url(self):
        self.js(r"""
const total = context.catalog.length;
evaluate('applyFilters()');
assert.equal(count(), total);
ready();
evaluate(`filters.tags=['tag-flowers','tag-longing'];filters.tagMode='any';applyFilters()`);
assert.equal(count(), 5);
assert.match(location.href, /tags=tag-flowers%2Ctag-longing&tag_mode=any/);
assert.equal(element('recentSection').style.display, 'none');
evaluate(`document.getElementById('languageSelect').value='法语';applyFilters()`);
assert.equal(count(), 2);
evaluate(`document.getElementById('languageSelect').value='all';filters.tagMode='all';applyFilters()`);
assert.equal(count(), 1);
assert.match(element('activeFiltersList').innerHTML, /作品标签：花卉/);
assert.match(element('activeFiltersList').innerHTML, /data-filter-key="tag:tag-longing"/);
evaluate(`removeActiveFilter('tag:tag-longing')`);
assert.equal(count(), 3);
assert.doesNotMatch(location.href, /tag-longing|tag_mode/);
evaluate(`filters.favoritesOnly=true;applyFilters()`);
assert.equal(count(), 0);
evaluate(`clearFiltersAndRetry()`);
assert.equal(count(), total);
assert.doesNotMatch(location.href, /tags=/);
""")

    def test_loading_failure_and_unknown_tags_never_show_the_whole_library(self):
        self.js(r"""
history.replaceState(null, '', '?tags=tag-flowers');
evaluate(`scoreRepertoireState='loading';restoreLibraryView();applyFilters()`);
assert.deepEqual(Array.from(evaluate('filters.tags')), ['tag-flowers']);
assert.equal(count(), 0);
assert.match(element('noResult').innerHTML, /正在加载作品标签/);
evaluate(`scoreRepertoireState='failed';applyFilters()`);
assert.equal(count(), 0);
assert.match(element('noResult').innerHTML, /作品标签暂时无法加载/);
evaluate(`removeActiveFilter('tags:all')`);
assert.equal(count(), context.catalog.length);
// Without tag conditions the library works as before even when tags failed.
evaluate(`document.getElementById('searchInput').value='Après un rêve';performSearch()`);
assert(count() >= 2);
history.replaceState(null, '', '?tags=x%22%3E%3Cimg%20src%3Dx%3E,tag-flowers');
ready();
evaluate(`document.getElementById('searchInput').value='';restoreLibraryView();applyFilters()`);
assert.equal(count(), 0);
const chips = element('activeFiltersList').innerHTML;
assert.match(chips, /未知标签 x&quot;&gt;&lt;img/);
assert.doesNotMatch(chips, /<img/);
""")

    def test_history_and_tag_links(self):
        self.js(r"""
ready();
evaluate(`currentPage=2;applyFilters()`);
evaluate(`addTagFilter('tag-longing')`);
assert.match(location.href, /\?tags=tag-longing#mainContentArea$/);
assert.equal(history.entries.length, 1);
assert.equal(history.entries[0].state.libraryView.currentPage, 2);
assert.equal(history.entries[0].state.libraryView.filters.tags.length, 0);
assert.equal(evaluate('currentPage'), 1);
assert.equal(count(), 3);
const tagged = location.href;
// Back: the earlier URL and its saved view (page 2, no tags). The URL is left as it was.
location.href = history.entries[0].url;
evaluate(`restoreLibraryView(${JSON.stringify(history.entries[0].state.libraryView)});applyFilters()`);
assert.equal(evaluate('currentPage'), 2);
assert.equal(evaluate('filters.tags.length'), 0);
assert.equal(location.href, history.entries[0].url);
// A link opened without history state must also work from the URL alone.
location.href = tagged;
evaluate(`restoreLibraryView();applyFilters()`);
assert.deepEqual(Array.from(evaluate('filters.tags')), ['tag-longing']);
assert.equal(count(), 3);
history.replaceState(null, '', '?tags=tag-longing&composer=gabriel-faure');
evaluate(`restoreLibraryView();applyFilters()`);
assert.equal(count(), 2);
""")

    def test_tag_history_preserves_search_sort_and_active_filters(self):
        self.js(r"""
ready();
evaluate("document.getElementById('searchInput').value='梦后';performSearch();addTagFilter('tag-longing')");
assert.equal(count(), 2);
evaluate("document.getElementById('sortSelect').value='title_asc';applyFilters()");
const forward = {url: location.href, state:history.state};
function visit(entry) {
    history.replaceState(entry.state,'',entry.url);
    evaluate('restoreLibraryView(history.state?.libraryView);applyFilters()');
}
visit(history.entries[0]);
assert.equal(evaluate('filters.tags.length'),0);
visit(forward);
assert.equal(element('searchInput').value,'梦后');
assert.equal(evaluate('sortType'),'title_asc');
assert.equal(count(), 2);
evaluate("removeActiveFilter('tag:tag-longing')");
assert.deepEqual(Array.from(history.state.libraryView.filters.tags), []);
assert.doesNotMatch(location.href, /tags=/);
""")

    def test_legacy_id_cannot_substitute_for_public_id(self):
        self.js(r"""
ready();
const legacy = {id:'33690a6f-d550-5c1b-82b3-a52a12362a97',title:'Legacy'};
assert.equal(evaluate('renderListTags('+JSON.stringify(legacy)+')'),'');
context.catalog.push(legacy);
evaluate("filters.tags=['tag-dream'];applyFilters()");
assert.equal(count(),2);
""")

    def test_list_and_detail_markup(self):
        self.js(r"""
ready();
const F1 = '33690a6f-d550-5c1b-82b3-a52a12362a97';
const item = context.catalog.find(r => r.public_id === F1);
const list = evaluate(`renderListTags(${JSON.stringify(item)})`);
for (const name of ['梦境', '思念', '爱情', '法国艺术歌曲']) assert(list.includes('>' + name + '</button>'), name);
assert.match(list, /class="score-tag" data-score-tag="tag-dream"/);
assert.match(list, /class="score-tag secondary" data-score-tag="tag-longing"/);
assert.match(list, /href="repertoire\/index.html\?work=rep-0003"/);
assert.doesNotMatch(list, /onclick/);
const veilchen = context.catalog.find(r => r.public_id === '204bd0c3-c7b1-5187-8ff6-4216adeaeb04');
assert.match(evaluate(`renderListTags(${JSON.stringify(veilchen)})`), /另有 2 个/);
const plain = context.catalog.find(r => !evaluate(`scoreLinksFor(${JSON.stringify(r.public_id)}).length`));
assert.equal(evaluate(`renderListTags(${JSON.stringify(plain)})`), '');
evaluate(`renderDetailRepertoire(${JSON.stringify(F1)})`);
const box = element('mRepertoire');
assert.equal(box.hidden, false);
assert.match(box.innerHTML, /href="repertoire\/index.html\?work=rep-0003">曲目详情/);
assert.match(box.innerHTML, /本谱：F 调/);
evaluate(`renderDetailRepertoire('2150b5c8-95d6-5ac7-bb49-ef9db9c2e030')`);
assert.match(box.innerHTML, /英国田园乐派<\/strong>：作曲家风格背景/);
evaluate(`renderDetailRepertoire(${JSON.stringify(plain.public_id)})`);
assert.equal(box.innerHTML, '');
assert.equal(box.hidden, true);
""")


class ScoreLibraryAssetsTest(unittest.TestCase):
    def test_root_page_loads_only_the_needed_modules(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        scripts = re.findall(r'<script src="([^"?]+)', html)
        self.assertIn("repertoire/repertoire-core.js", scripts)
        self.assertIn("js/score-repertoire.js", scripts)
        self.assertNotIn("repertoire/repertoire.js", scripts)
        self.assertLess(scripts.index("js/score-repertoire.js"), scripts.index("js/app.js"))
        for asset in ("css/style.css", "js/score-repertoire.js"):
            self.assertRegex(html, re.escape(asset) + r"\?v=20261218-work-tags")
        self.assertRegex(html, re.escape("js/catalog-source.js") + r"\?v=20261225-fix")
        for asset in ("js/app.js", "js/search-aliases.js"):
            self.assertRegex(html, re.escape(asset) + r"\?v=20261226")
        self.assertLess(scripts.index("js/search-aliases.js"), scripts.index("js/app.js"))
        self.assertRegex(html, re.escape("repertoire/repertoire-core.js") + r"\?v=20261225-fix")
        self.assertIn('id="scoreTagFilter"', html)
        self.assertNotRegex(html, r'<details class="score-tag-filter[^"]*"[^>]*\bopen\b')
        self.assertIn('id="mRepertoire"', html)


if __name__ == "__main__":
    unittest.main()
