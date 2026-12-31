"""Vocal repertoire V0.1: data integrity, search, tags, sorting, detail and score links.

Formal data lives in repertoire/data/. Fictional scenarios live only in tests/fixtures/repertoire/.
Run: python -m unittest tests.test_repertoire -v
"""

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "repertoire"
DATA = MODULE / "data"
FIXTURE = ROOT / "tests/fixtures/repertoire/fictional.json"


def load_formal():
    read = lambda name: json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))
    return {"works": read("works")["works"], "versions": read("versions")["versions"],
            "composers": read("composers")["composers"], "tags": read("tags")}


PRELUDE = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const C = require('./repertoire/repertoire-core.js');
const read = name => JSON.parse(fs.readFileSync('repertoire/data/' + name + '.json', 'utf8'));
const formal = {works: read('works').works, versions: read('versions').versions,
    composers: read('composers').composers, tags: read('tags')};
const fixture = JSON.parse(fs.readFileSync('tests/fixtures/repertoire/fictional.json', 'utf8'));
const clone = value => JSON.parse(JSON.stringify(value));
const ids = (index, search) => C.filterWorks(index, C.parseCriteria(search)).map(w => w.id);
const F = C.buildIndex(fixture);
const R = C.buildIndex(formal);
// The six V0.1 works, indexed alone with their V0.1 editions.
const SAMPLE = new Set(['rep-0001', 'rep-0002', 'rep-0003', 'rep-0004', 'rep-0005', 'rep-0006']);
// Editions a tag batch added to a sample later (the d minor Après un rêve) stay out of the V0.1 counts.
const LATER = new Set(['rep-0003-v3']);
const S = C.buildIndex({...formal, works: formal.works.filter(w => SAMPLE.has(w.id)).map(w => SAMPLE.has(w.parent_id) || !w.parent_id ? w : {...w, parent_id: null}),
    versions: formal.versions.filter(v => SAMPLE.has(v.work_id) && !LATER.has(v.id))});
"""


@unittest.skipUnless(shutil.which("node"), "requires Node.js")
class RepertoireCoreTest(unittest.TestCase):
    def node(self, script):
        result = subprocess.run(["node", "-e", PRELUDE + script], cwd=ROOT, capture_output=True,
                                text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)

    def test_formal_and_fixture_data_validate(self):
        self.node(r"""
assert.deepEqual(C.validate(formal), []);
assert.deepEqual(C.validate(fixture), []);
""")

    def test_encyclopedia_topics_and_reading_references(self):
        self.node(r"""
const encyclopedia = JSON.parse(fs.readFileSync('encyclopedia/categories.json', 'utf8')).categories;
const index = C.buildIndex({...formal, encyclopedia});
const topics = formal.tags.encyclopedia_topics;
assert.equal(index.topics.size, topics.length);
assert.equal(index.categories.length, 10);
for (const cat of index.categories) assert.ok(index.encyclopedia.has(cat.reading_id), cat.id);
for (const tag of index.tags.values()) if (tag.reading_id) assert.ok(index.encyclopedia.has(tag.reading_id));
for (const row of topics) {
    const t = index.topics.get(row.category_id);
    assert.ok(t.guide && t.group.name_zh && t.name_en);
    assert.equal(Object.keys(row.match).length, 1);
    for (const id of row.match.work_ids || []) assert.ok(index.works.has(id));
    for (const id of row.match.tag_ids || []) assert.ok(index.tags.has(id));
    assert.equal(ids(index, 'topic=' + t.id).length, t.count);
}
// The fifteen topics were chosen for the V0.1 samples; batch works join one only where a topic's rule reaches them.
assert.ok([...index.works.values()].filter(w => SAMPLE.has(w.id)).every(w => w.topicIds.size));
assert.equal(C.facetOptions(index).topic.length, topics.length);
assert.deepEqual(ids(index, 'topic=twelve-tone-technique'), ['rep-0006']);
assert.deepEqual(ids(index, 'topic=music-poetry-relations&tags=tag-flowers&lang=de'), ['rep-0002']);
assert.deepEqual(ids(index, 'topic=music-poetry-relations&tags=tag-flowers,tag-longing'), ['rep-0006']);
assert.equal(ids(index, 'topic=music-poetry-relations&tags=tag-flowers,tag-longing&tag_mode=any').length, 2);
const c = C.parseCriteria('topic=french-melodie,art-song-genre&lang=fr');
assert.deepEqual(C.parseCriteria(C.serializeCriteria(c)), c);
assert.deepEqual(C.filterWorks(index, c).map(w => w.id).filter(id => SAMPLE.has(id)), ['rep-0003']);
assert.deepEqual(ids(index, 'topic=unknown'), []);
assert.deepEqual(ids(R, 'topic=twelve-tone-technique'), []);
assert.deepEqual(ids(R, 'tags=tag-twelve-tone'), ['rep-0006']);
""")

    def test_style_tags_use_canonical_encyclopedia_entries(self):
        self.node(r"""
const encyclopedia = JSON.parse(fs.readFileSync('encyclopedia/categories.json', 'utf8')).categories;
const index = C.buildIndex({...formal, encyclopedia});
assert.deepEqual(C.validate({...formal, encyclopedia}), []);
for (const g of index.tagGroups.values()) {
    const entry = index.encyclopedia.get(g.id);
    assert.equal(g.name_zh, entry.name_zh);
    assert.equal(g.name_en, entry.name_en);
}
const styles = [...index.tags.values()].filter(t => t.group_id === 'styles');
assert.ok(styles.length);
for (const tag of styles) {
    const entry = index.encyclopedia.get(tag.reading_id);
    assert.ok(entry && !entry.target_id, tag.id);
    assert.ok([tag.name_zh, ...tag.aliases].includes(entry.name_zh), tag.id);
    assert.equal(tag.name_en, entry.name_en);
    assert.equal(tag.category, 'musical-features');
}
const pastoral = styles.find(t => t.name_zh === '英国田园乐派');
assert.equal(pastoral.reading_id, 'emergence-english-pastoralism');
// Among the V0.1 samples only rep-0005 carries the style; tag batches add English songs of their own.
const inSample = list => list.filter(id => SAMPLE.has(id));
assert.deepEqual(inSample(C.worksForTag(index, pastoral.id).secondary.map(w => w.id)), ['rep-0005']);
for (const q of ['英国田园乐派', '英国田园乐派的形成', 'English Pastoral School', 'English pastoralism']) {
    assert.deepEqual(new Set(ids(index, 'q=' + q)), new Set(ids(index, 'tags=' + pastoral.id)));
}
assert.deepEqual(inSample(ids(index, 'tags=' + pastoral.id + ',tag-walking&lang=en')), ['rep-0005']);
assert.deepEqual(inSample(ids(index, 'tags=' + pastoral.id + ',tag-flowers')), []);
const either = ids(index, 'tags=' + pastoral.id + ',tag-flowers&tag_mode=any');
assert.deepEqual(new Set(either), new Set([...ids(index, 'tags=' + pastoral.id), ...ids(index, 'tags=tag-flowers')]));
assert.equal(either.filter(id => SAMPLE.has(id)).length, 3);
assert.deepEqual(inSample(ids(index, 'tags=tag-late-romanticism')), ['rep-0004']);
assert.deepEqual(ids(index, 'tags=tag-post-wagnerianism'), ['rep-1255']);
assert.ok(index.tags.has('tag-post-wagnerianism'));
const choices = C.facetOptions(index).tags.flatMap(g => g.tags.map(t => t.value));
assert.ok(choices.includes(pastoral.id) && choices.includes('tag-post-wagnerianism'));
assert.equal(choices.length, new Set(choices).size);
assert.deepEqual(inSample(ids(R, 'tags=' + pastoral.id)), ['rep-0005']);
const bad = clone(formal);
bad.tags.tags.at(-1).reading_id = pastoral.reading_id;
assert.ok(C.validate(bad).some(msg => msg.includes('重复关联百科条目')));
""")

    def test_first_samples_counts(self):
        self.node(r"""
assert.equal(S.works.size, 6);
assert.equal(new Set([...S.works.values()].map(w => w.composer_id)).size, 6);
assert.deepEqual([...new Set([...S.works.values()].flatMap(w => w.languages))].sort(), ['de','en','fr','it','ru','zh']);
const scores = [...S.works.values()].flatMap(w => w.scoreLinks.map(s => s.public_id));
assert.equal(scores.length, 15);
assert.equal(new Set(scores).size, 15);
assert.deepEqual(S.works.get('rep-0001').scoreLinks.map(s => s.role).sort(),
    ['contained', ...Array(6).fill('standalone')]);
// Route keys must equal the site's composer IDs from the handoff.
assert.deepEqual(formal.composers.slice(0, 6).map(c => C.routeKey(c.name)), ['giulio-caccini','wolfgang-amadeus-mozart',
    'gabriel-faure','sergei-rachmaninoff','ralph-vaughan-williams','罗忠镕']);
assert.ok(formal.composers.every(c => c.route_key === C.routeKey(c.name)));
""")

    def test_first_samples_handoff_checks(self):
        self.node(r"""
const title = (search) => ids(S, search).map(id => S.works.get(id).title_original);
assert.deepEqual(title('tags=tag-flowers,tag-twelve-tone&tag_mode=any').sort(), ['Das Veilchen', '涉江采芙蓉'].sort());
assert.deepEqual(title('tags=tag-flowers,tag-twelve-tone'), ['涉江采芙蓉']);
assert.deepEqual(title('tags=tag-flowers&lang=de'), ['Das Veilchen']);
for (const q of ['梦后', 'Après un rêve', 'apres un reve', 'Op. 7 No. 1']) assert.deepEqual(title('q=' + encodeURIComponent(q)), ['Après un rêve'], q);
const reve = S.works.get(ids(S, 'q=梦后')[0]);
assert.equal(reve.versions.length, 2);
assert.equal(reve.scoreLinks.length, 2);
// Cyrillic and Chinese find the same work; so do poet spellings.
for (const q of ['春潮', 'Весенние воды', 'весенние', 'Тютчев', 'Tyutchev', 'Rachmaninov']) assert.deepEqual(title('q=' + encodeURIComponent(q)), ['Весенние воды'], q);
assert.deepEqual(title('q=' + encodeURIComponent('KV 476')), ['Das Veilchen']);
assert.deepEqual(title('q=' + encodeURIComponent('K. 476')), ['Das Veilchen']);
assert.deepEqual(title('q=' + encodeURIComponent('Songs of Travel')), ['The vagabond']);
// Anonymous texts are searchable but never grouped as one author option.
assert.equal(C.facetOptions(R).author.some(a => a.label.includes('佚名')), false);
assert.equal(ids(S, 'q=' + encodeURIComponent('佚名')).length, 2);
// Version voices come from score records and stay out of composer-designated voices.
const rach = S.works.get('rep-0004');
assert.deepEqual([...rach.voicesDesignated], []);
assert.deepEqual(ids(S, 'voice=baritone&voice_source=designated'), []);
assert.deepEqual(ids(S, 'voice=baritone'), ['rep-0004']);
""")

    def test_caccini_tag_evidence_and_scope(self):
        self.node(r"""
const books = ['rep-0227', 'rep-0250'].map(id => R.works.get(id));
assert.deepEqual(books.map(b => b.children.length), [23, 29]);
const children = books.flatMap(b => b.children);
for (const book of books) {
    assert(book.sources.some(s => s.citation.includes('Hitchcock') && s.url.startsWith('https://')));
    for (const song of book.children) {
        const primary = song.sources.find(s => s.citation.includes('歌词与谱面'));
        assert.match(primary.citation, /PDF 第 [0-9–]+ 页/);
        const score = new URL(primary.url).searchParams.get('score');
        assert(song.scoreLinks.some(s => s.public_id === score && s.role !== 'excerpt'), song.id);
        assert(song.tagLinks.some(t => t.weight === 'core' && t.context?.trim()), song.id);
        assert(song.sources.some(s => s.citation.includes('Hitchcock')), song.id);
    }
}
const tagged = id => children.filter(w => w.expandedTags.has(id)).map(w => w.id);
assert.deepEqual(tagged('tag-sonnet'), ['rep-0266','rep-0268']);
assert.deepEqual(tagged('tag-strophic-writing'), [...books[0].children.slice(13), ...books[1].children.slice(19)].map(w => w.id));
assert(tagged('tag-martial-metaphor').includes('rep-0232'));
assert(!tagged('tag-war').includes('rep-0232'));
assert.deepEqual(ids(R, 'tags=tag-sonnet,tag-faith'), ['rep-0268', 'rep-1346']);
""")

    def test_dichterliebe_batch(self):
        self.node(r"""
const batch = [...R.works.values()].filter(w => w.batch_id === 'batch-001-dichterliebe');
assert.equal(batch.length, 17);
assert.ok(batch.every(w => w.review_status === 'pending' && w.tagLinks.length));
const cycle = R.works.get('rep-0007');
assert.equal(cycle.title_original, 'Dichterliebe');
assert.equal(cycle.composer.name, 'Robert Schumann');
assert.equal(cycle.composer.birth_year, 1810);
assert.match(cycle.composer.birth_year_source, /^https:\/\//);
assert.equal(cycle.composition_year_start, 1840);
assert.deepEqual(cycle.children.map(w => w.sequence), Array.from({length: 16}, (_, i) => i + 1));
const sets = cycle.scoreLinks.map(s => s.public_id).sort();
assert.equal(sets.length, 2);
for (const song of cycle.children) {
    assert.equal(song.catalog_number, 'Op. 48 No. ' + song.sequence);
    assert.deepEqual(song.scoreLinks.filter(s => s.role === 'contained').map(s => s.public_id).sort(), sets, song.id);
    assert.equal(song.versions.length, song.sequence === 7 ? 3 : 4, song.id);
}
assert.deepEqual(ids(R, 'q=' + encodeURIComponent('我不怨恨')), ['rep-0014']);
const lied = new Set(ids(R, 'tags=tag-german-lied'));
assert.ok(batch.every(w => lied.has(w.id)));
assert.ok(ids(R, 'tags=tag-heartbreak').includes('rep-0014'));
""")

    def test_chinese_and_latin_search(self):
        self.node(r"""
assert.deepEqual(ids(F, 'q=' + encodeURIComponent('测试晚歌')), ['fw-1']);
assert.deepEqual(ids(F, 'q=' + encodeURIComponent('晚歌')), ['fw-1']);
assert.deepEqual(ids(F, 'q=abendlied'), ['fw-1']);
assert.deepEqual(ids(F, 'q=' + encodeURIComponent('ABENDLIED  probe')), ['fw-1']);
// Diacritics and ß fold: Müßig = mussig = 米西希.
for (const q of ['Müßig', 'mussig', '米西希']) assert.deepEqual(ids(F, 'q=' + encodeURIComponent(q)).sort(), ['fw-3','fw-4','fw-5'], q);
assert.deepEqual(ids(F, 'q=' + encodeURIComponent('测试词作者')), ['fw-1']);
assert.deepEqual(ids(F, 'q=textor').sort(), ['fw-1','fw-2']);
// A song is found by its cycle title.
assert.deepEqual(ids(F, 'q=probezyklus').sort(), ['fw-3','fw-4','fw-5']);
""")

    def test_tag_all_any_hierarchy_and_tag_pages(self):
        self.node(r"""
assert.deepEqual(ids(F, 'tags=t-night,t-legato'), ['fw-1']);
assert.deepEqual(ids(F, 'tags=t-night,t-legato&tag_mode=any').sort(), ['fw-1','fw-4']);
// A parent tag includes works tagged with its children.
assert.deepEqual(ids(F, 'tags=t-love').sort(), ['fw-1','fw-2']);
assert.deepEqual(ids(F, 'tags=t-unrequited'), ['fw-2']);
const page = C.worksForTag(F, 't-sea');
assert.deepEqual(page.core.map(w => w.id), ['fw-2']);
assert.deepEqual(page.secondary.map(w => w.id), ['fw-5']);
const love = C.worksForTag(F, 't-love');
assert.deepEqual(love.core.map(w => w.id), ['fw-1']);
assert.deepEqual(love.secondary.map(w => w.id), ['fw-2']);
// Options come from data: an unused tag and unused languages are not offered.
const o = C.facetOptions(F);
assert.equal(o.tags.flatMap(g => g.tags).some(t => t.value === 't-unused'), false);
assert.deepEqual(o.lang.map(l => l.value).sort(), ['de','en','it']);
assert.ok(o.difficulty.some(d => d.value === C.UNKNOWN));
""")

    def test_combined_conditions_years_voices_difficulty(self):
        self.node(r"""
assert.deepEqual(ids(F, 'lang=de&difficulty=1'), ['fw-4']);
// Difficulty counts the work and each of its versions.
assert.deepEqual(ids(F, 'difficulty=3'), ['fw-4']);
assert.deepEqual(ids(F, 'difficulty=unknown').sort(), ['fw-2','fw-3','fw-5']);
assert.deepEqual(ids(F, 'composer=tc-1&lang=en'), ['fw-6']);
assert.deepEqual(ids(F, 'author=clara-textor&period=classical'), ['fw-2']);
// Year ranges overlap the composition span; unknown years never match.
assert.deepEqual(ids(F, 'year_from=1793&year_to=1800'), ['fw-2']);
assert.deepEqual(ids(F, 'year_from=1870').sort(), ['fw-3','fw-4']);
assert.deepEqual(ids(F, 'year_to=1800'), ['fw-2']);
assert.deepEqual(C.parseCriteria('year_from=1900&year_to=1800').yearFrom, 1800);
// Two voice sources.
assert.deepEqual(ids(F, 'voice=soprano').sort(), ['fw-1','fw-2']);
assert.deepEqual(ids(F, 'voice=soprano&voice_source=designated'), ['fw-2']);
assert.deepEqual(ids(F, 'voice=soprano&voice_source=recommended'), ['fw-1']);
assert.deepEqual(ids(F, 'voice=low'), ['fw-4']);
assert.deepEqual(ids(F, 'genre=aria&tags=t-sea&lang=it&voice=soprano'), ['fw-2']);
""")

    def test_real_tags_authors_birth_years_and_search_modes(self):
        self.node(r"""
assert.equal(R.categories.length, 10);
assert.ok([...R.works.values()].every(w => w.tagLinks.length));
assert.deepEqual(ids(S, 'q=flowers').sort(), ['rep-0002','rep-0006']);
assert.deepEqual(ids(R, 'q=dodecaphony'), ['rep-0006']);
// Goethe: Das Veilchen, plus Schumann's Wilhelm Meister set and its nine songs.
assert.deepEqual(ids(R, 'q=歌德').sort(), ['rep-0002', ...Array.from({length: 10}, (_, i) => 'rep-0' + (280 + i)), 'rep-0348', 'rep-0354', 'rep-0452', 'rep-0459', 'rep-0477', 'rep-0508', 'rep-0521', 'rep-0630', 'rep-0631', 'rep-0632', 'rep-0633', 'rep-0634', 'rep-0635', 'rep-0636', 'rep-0637', 'rep-0638', 'rep-0639', 'rep-0640', 'rep-0641', 'rep-0642', 'rep-0643', 'rep-0644', 'rep-0645', 'rep-0646', 'rep-0647', 'rep-0648', 'rep-0649', 'rep-0650', 'rep-0651', 'rep-0652', 'rep-0653', 'rep-0654', 'rep-0655', 'rep-0656', 'rep-0657', 'rep-0658', 'rep-0659', 'rep-0660', 'rep-0661', 'rep-0662', 'rep-0663', 'rep-0664', 'rep-0665', 'rep-0666', 'rep-0667', 'rep-0668', 'rep-0669', 'rep-0670', 'rep-0671', 'rep-0672', 'rep-0673', 'rep-0674', 'rep-0675', 'rep-0676', 'rep-0677', 'rep-0678', 'rep-0679', 'rep-0892', 'rep-0893', 'rep-0894', 'rep-0895', 'rep-0896', 'rep-0897', 'rep-0898', 'rep-0899', 'rep-0900', 'rep-0901', 'rep-0902', 'rep-0903', 'rep-0904', 'rep-0905', 'rep-0906', 'rep-0907', 'rep-0908', 'rep-0909', 'rep-0910', 'rep-1096', 'rep-1220', 'rep-1222', 'rep-1226', 'rep-1230', 'rep-1232', 'rep-1268', 'rep-1275', 'rep-1389', 'rep-1787', 'rep-1810', 'rep-1847', 'rep-1848', 'rep-1849', 'rep-1850', 'rep-1851', 'rep-1852', 'rep-1853', 'rep-1876', 'rep-1877', 'rep-1878', 'rep-1879', 'rep-1880', 'rep-1881', ...Array.from({length: 43}, (_, i) => 'rep-' + (2010 + i)), 'rep-2298', 'rep-2372', 'rep-2411', 'rep-2576', 'rep-2589', 'rep-2590', 'rep-2611', 'rep-2624', 'rep-2835', 'rep-2836', 'rep-2837', 'rep-2838', 'rep-2839', 'rep-2840', 'rep-2841', 'rep-2959', 'rep-2960', 'rep-2961', 'rep-2962', 'rep-2972', 'rep-2973', 'rep-2974', 'rep-2975', 'rep-3004', 'rep-3032', 'rep-3035', 'rep-3488', 'rep-3551', 'rep-3556', 'rep-3607', 'rep-3613', 'rep-3614', 'rep-4154', 'rep-4155', 'rep-4156', 'rep-4157', 'rep-4158', 'rep-4159', 'rep-4188', 'rep-4189', 'rep-4190', 'rep-4191', 'rep-4192', 'rep-4193', 'rep-4194', 'rep-4195', 'rep-4196', 'rep-4197', 'rep-4198', 'rep-4199', 'rep-4200', 'rep-4377', 'rep-4378', 'rep-4379', 'rep-4380', 'rep-4381', 'rep-4382', 'rep-4383', 'rep-4384', 'rep-4385', 'rep-4386', 'rep-4387', 'rep-4388', 'rep-4389', 'rep-4390', 'rep-4391', 'rep-4392', 'rep-4393', 'rep-4394', 'rep-4395', 'rep-4396', 'rep-4397', 'rep-4398', 'rep-4399', 'rep-4401', 'rep-4402', 'rep-4403', 'rep-4404', 'rep-4405', 'rep-4406', 'rep-4407', 'rep-4408', 'rep-4409', 'rep-4410', 'rep-4400', 'rep-4800', 'rep-4816', 'rep-4823', 'rep-4926', 'rep-4990', 'rep-5093', 'rep-5094', 'rep-5121', 'rep-5123', 'rep-5186', 'rep-5190', 'rep-5196', 'rep-5204', 'rep-5205', 'rep-5207', 'rep-5211', 'rep-5213', 'rep-5215', 'rep-5379', 'rep-5380', 'rep-5381', 'rep-5382', 'rep-5383', 'rep-5384', 'rep-5385', 'rep-5386', 'rep-5387', 'rep-5388', 'rep-5400', 'rep-5401', 'rep-5402', 'rep-5403', 'rep-5404', 'rep-5405', 'rep-5406', 'rep-5407', 'rep-5408', 'rep-5409', 'rep-5410', 'rep-5411', 'rep-5412', 'rep-5413', 'rep-5414', 'rep-5415', 'rep-5473', 'rep-5474', 'rep-5591', 'rep-7533', 'rep-7540', 'rep-7842', 'rep-7845', 'rep-7854', 'rep-7856', 'rep-7860', 'rep-8117', 'rep-9101', 'rep-10675', 'rep-10704', 'rep-10716', 'rep-10741', 'rep-10746', 'rep-10822', 'rep-10826', 'rep-11873', 'rep-11874', 'rep-11875', 'rep-11876', 'rep-11980', 'rep-12044', 'rep-12049', 'rep-12053', 'rep-12055', 'rep-12624', 'rep-12653', 'rep-12668', 'rep-12895', 'rep-12901'].sort());
assert.deepEqual(ids(R, 'q=Op.+14+No.+1').sort(), ['rep-0424', 'rep-10717', 'rep-11775', 'rep-11897', 'rep-2461', 'rep-2771', 'rep-2885', 'rep-3657', 'rep-4105', 'rep-4575', 'rep-7887', 'rep-7901']);
assert.deepEqual(ids(R, 'q=Op14+No11'), ['rep-0004']);
assert.deepEqual(ids(S, 'sort=composer-birth'), ['rep-0002','rep-0003','rep-0005','rep-0004','rep-0006','rep-0001']);
// Composers without a sourced birth year sort after every dated one.
const byBirth = ids(R, 'sort=composer-birth');
const years = byBirth.map(id => R.works.get(id).composer.birth_year);
const dated = years.filter(y => y != null);
assert.deepEqual(years.slice(0, dated.length), [...dated].sort((x, y) => x - y));
assert.deepEqual(byBirth.filter(id => SAMPLE.has(id)).slice(0, 5), ['rep-0002','rep-0003','rep-0005','rep-0004','rep-0006']);
assert.equal(C.serializeCriteria(C.parseCriteria('tag_mode=any')), 'tag_mode=any');
assert.equal(C.serializeCriteria(C.parseCriteria('year_from=179&year_to=2110&sort=constructor')), '');
assert.ok(C.worksForTag(R,'tag-love').secondary.length > 0);
""")

    def test_empty_results(self):
        self.node(r"""
assert.deepEqual(ids(F, 'q=nothingmatches'), []);
assert.deepEqual(ids(F, 'lang=it&difficulty=1'), []);
assert.deepEqual(ids(F, 'tags=t-unused'), []);
const empty = C.buildIndex({works: [], versions: [], composers: [], tags: {categories: [], tags: []}});
assert.deepEqual(ids(empty, ''), []);
assert.deepEqual(C.facetOptions(empty).composer, []);
""")

    def test_sorting_puts_unknown_last(self):
        self.node(r"""
assert.deepEqual(ids(F, 'sort=composer-birth&lang=de,it,en'), ['fw-1','fw-6','fw-4','fw-3','fw-5','fw-2']);
assert.deepEqual(ids(F, 'sort=year'), ['fw-2','fw-1','fw-4','fw-3','fw-6','fw-5']);
assert.deepEqual(ids(F, 'sort=year-desc'), ['fw-4','fw-3','fw-1','fw-2','fw-6','fw-5']);
assert.deepEqual(ids(F, 'sort=difficulty'), ['fw-4','fw-1','fw-6','fw-2','fw-3','fw-5']);
assert.deepEqual(ids(F, 'sort=difficulty-desc'), ['fw-6','fw-4','fw-1','fw-2','fw-3','fw-5']);
assert.deepEqual(ids(F, 'sort=title'), ['fw-1','fw-2','fw-4','fw-3','fw-6','fw-5']);
""")

    def test_detail_relations_and_versions(self):
        self.node(r"""
const cycle = F.works.get('fw-3'), song = F.works.get('fw-4');
assert.equal(song.parent, cycle);
assert.deepEqual(cycle.children.map(w => w.sequence), [1, 2]);
const loose = clone(fixture);
loose.works.find(w => w.parent_id === 'fw-3' && w.sequence === 1).sequence = null;
assert.deepEqual(C.buildIndex(loose).works.get('fw-3').children.map(w => w.sequence), [2, null]);
assert.deepEqual(song.versions.map(v => v.key), ['G 调', '降 E 调']);
assert.deepEqual(song.difficulties, [1, 3]);
assert.deepEqual([...song.voicesRecommended].sort(), ['high', 'low']);
assert.equal(C.yearLabel(F.works.get('fw-2')), '1790–1795');
assert.equal(C.yearLabel(F.works.get('fw-6')), '');
assert.equal(C.pitchNumber('C4'), 60);
assert.equal(C.pitchNumber('Bb3'), 58);
assert.equal(C.pitchNumber('H4'), null);
""")

    def test_sample_with_a_later_edition(self):
        self.node(r"""
const reve = R.works.get('rep-0003');
assert.deepEqual(reve.versions.map(v => v.key), ['F 调', '降 E 调', 'd 小调']);
assert.equal(reve.scoreLinks.length, 3);
assert.equal(R.works.get(reve.parent_id).title_original, 'Vingt mélodies, 1er recueil');
""")

    def test_multi_version_deduplication(self):
        self.node(r"""
// Both versions match "high or low"; the work appears once.
assert.deepEqual(ids(F, 'voice=high,low'), ['fw-4']);
assert.deepEqual(ids(F, 'difficulty=1,3'), ['fw-4']);
// The same score listed at work and version level yields one link, and validation flags it.
const data = clone(fixture);
data.versions[1].scores.push({public_id: '00000000-0000-4000-8000-00000000000c'});
const work = C.buildIndex(data).works.get('fw-4');
assert.equal(work.scoreLinks.filter(s => s.public_id.endsWith('0c')).length, 1);
assert.ok(C.validate(data).some(e => e.includes('已关联到同一作品')));
""")

    def test_validation_rejects_bad_ids_and_links(self):
        self.node(r"""
const expect = (mutate, text) => {
    const data = clone(fixture);
    mutate(data);
    const errors = C.validate(data);
    assert.ok(errors.some(e => e.includes(text)), text + ' not in ' + JSON.stringify(errors));
};
expect(d => { d.works[1].id = 'fw-1'; }, 'ID 重复');
expect(d => { d.versions[0].id = 't-love'; }, 'ID 重复');
expect(d => { d.works[0].composer_id = 'tc-9'; }, '作曲家不存在');
expect(d => { d.works[3].parent_id = 'fw-9'; }, '所属作品不存在');
expect(d => { d.works[4].sequence = 1; }, '序号相同');
expect(d => { d.works[0].tags.push({tag_id: 't-nope', weight: 'core'}); }, '标签不存在');
expect(d => { d.works[0].tags[0].weight = 'main'; }, '标签权重');
expect(d => { d.versions[0].work_id = 'fw-9'; }, '作品不存在');
expect(d => { d.tags.tags[0].parent_id = 't-unrequited'; }, '循环');
expect(d => { d.tags.tags[2].aliases = ['恋爱']; }, '重复');
expect(d => { delete d.tags.tags[2].definition; }, '定义');
expect(d => { d.works[2].sequence = -1; d.works[2].collection_title = 'C'; }, '序号无效');
expect(d => { d.versions[0].tessitura_high = 'C9'; }, '超出音域');
expect(d => { d.tags.tags[1].category = 'nature'; }, '父标签分类不同');
expect(d => { d.works[0].languages = ['xx']; }, '未知语言');
expect(d => { d.works[0].difficulty = 6; }, '难度');
expect(d => { d.works[1].composition_year_end = 1700; }, '颠倒');
expect(d => { d.versions[0].range_low = 'A6'; }, '音域上下颠倒');
expect(d => { d.versions[0].scores[0].public_id = 'not-a-uuid'; }, 'public_id 无效');
expect(d => { d.composers[1].birth_year = 1800; }, '出生年份需注明依据');
expect(d => { d.composers[0].route_key = 'anna'; }, 'route_key');
expect(d => { d.versions[0].assessments[0].stamina = 2; }, '未知评价项');
""")

    def test_catalog_identity_and_links(self):
        self.node(r"""
const rows = [
    {public_id: '00000000-0000-4000-8000-00000000000a', title: 'Erstes Lied（高声部）', composer: 'Jörg Müßig/米西希', bilingual_title: {catalog_number: 'Op. 9 No. 1'}},
    {public_id: '00000000-0000-4000-8000-00000000000b', title: 'Erstes Lied（低声部）', composer: 'Bruno Probe', bilingual_title: {catalog_number: ''}},
    {public_id: '00000000-0000-4000-8000-00000000000c', title: 'Probezyklus', composer: 'Jörg Müßig'},
    {public_id: '00000000-0000-4000-8000-00000000000c', title: 'Probezyklus 2', composer: 'Jörg Müßig'},
];
const index = C.buildIndex(fixture, {catalog: C.makeCatalog(rows)});
const links = Object.fromEntries(index.works.get('fw-4').scoreLinks.map(s => [s.public_id.slice(-1), s.status]));
assert.deepEqual(links, {c: 'missing', a: 'available', b: 'mismatch'});
// A complete set filed under two numbers holds the songs of both, and nothing else.
const pair = clone(rows); pair[0].bilingual_title.catalog_number = 'Op. 9、Op. 10';
const roles = clone(fixture); roles.versions.forEach(v => v.scores.forEach(s => { s.role = 'contained'; }));
const statusFor = number => { const r = clone(pair); r[0].bilingual_title.catalog_number = number;
    return C.buildIndex(roles, {catalog: C.makeCatalog(r)}).works.get('fw-4').scoreLinks.find(s => s.public_id.endsWith('a')).status; };
assert.equal(statusFor('Op. 9、Op. 10'), 'available');
assert.equal(statusFor('Op. 8、Op. 10'), 'mismatch');
assert.equal(statusFor('Op. 90、Op. 10'), 'mismatch');
// Standalone score with another catalogue number is rejected.
const other = clone(rows); other[0].bilingual_title.catalog_number = 'Op. 9 No. 2';
assert.equal(C.buildIndex(fixture, {catalog: C.makeCatalog(other)}).works.get('fw-4').scoreLinks.find(s => s.version_id === 'fv-4a').status, 'mismatch');
// Without a catalogue every link is listed as unverified and search still works.
assert.ok(F.works.get('fw-4').scoreLinks.every(s => s.status === 'unverified'));
assert.equal(C.scoreUrl('00000000-0000-4000-8000-00000000000a'), '../index.html?score=00000000-0000-4000-8000-00000000000a');
""")

    def test_live_index_rejects_wrong_work_by_same_composer(self):
        self.node(r"""
global.window = global;
require('./js/composer-index.js');
const rows = JSON.parse(fs.readFileSync('data.json','utf8'));
const people = ComposerIndex.build(rows);
const build = () => C.buildIndex(formal, {catalog:C.makeCatalog(rows, people.idsFor)});
const all = [...build().works.values()].flatMap(w=>w.scoreLinks);
const listed = formal.versions.flatMap(v => v.scores).length + formal.works.flatMap(w => w.scores || []).length;
assert.equal(all.length, listed);
assert.ok(all.every(link => link.status === 'available'), JSON.stringify(all.filter(l => l.status !== 'available').map(l => [l.public_id, l.status])));
const mozart = build().works.get('rep-0002').scoreLinks[0].row;
const status = () => build().works.get('rep-0002').scoreLinks[0].status;
mozart.title = 'Der Zauberer（魔术师）, K.472';
assert.equal(status(), 'mismatch');
mozart.title = 'Das Veilchen（紫罗兰）, K.4760';
assert.equal(status(), 'mismatch');
mozart.title = 'Das Veilchen（紫罗兰）, KV 476';
assert.equal(status(), 'available');
rows.splice(rows.indexOf(mozart),1);
assert.equal(status(), 'missing');
""")

    def test_url_state_round_trip(self):
        self.node(r"""
const search = 'q=Fa%C3%BAr%C3%A9&composer=a,b&lang=fr&voice=tenor&voice_source=designated&difficulty=unknown&tags=x,y&tag_mode=any&year_from=1800&year_to=1900&sort=difficulty';
const c = C.parseCriteria(search);
assert.deepEqual(C.parseCriteria(C.serializeCriteria(c)), c);
assert.equal(C.serializeCriteria(C.parseCriteria('sort=bogus&voice_source=x&tag_mode=y')), '');
assert.ok(C.isEmptyCriteria(C.parseCriteria('sort=year')));
""")


SACRED_GENRES = {"mass", "requiem", "passion", "oratorio", "oratorio-aria", "cantata", "motet", "psalm-hymn",
                 "sacred-chorus", "sacred-song"}
SECULAR_CATEGORIES = {"chorus": "合唱作品", "melodrama": "其他", "aria": "歌剧咏叹调",
                      "opera-ensemble": "歌剧重唱"}
SECULAR_ORATORIO = "音乐会咏叹调/世俗康塔塔"  # Schumann's Peri and Faust, Beethoven's and Brahms's cantatas
SACRED_CATEGORIES = {"宗教声乐作品", "宗教声乐作品总谱", "合唱作品"}
# The catalogue credits one person under two spellings; js/composer-index.js joins them.
COMPOSER_SPELLINGS = {"J.S. Bach": "Johann Sebastian Bach", "Camille Saint-Saëns": "Saint-Saëns", "Smetana, Bedřich": "Bedřich Smetana"}


class RepertoireDataTest(unittest.TestCase):
    """Checks against the site catalogue and encyclopedia without loading them into the page."""

    @classmethod
    def setUpClass(cls):
        cls.data = load_formal()
        cls.catalogue = json.loads((ROOT / "data.json").read_text(encoding="utf-8-sig"))

    def test_scores_are_on_the_shelf_once_and_match_composer(self):
        counts = {}
        for row in self.catalogue:
            counts[row.get("public_id")] = counts.get(row.get("public_id"), 0) + 1
        rows = {row["public_id"]: row for row in self.catalogue if row.get("public_id")}
        composers = {c["id"]: c for c in self.data["composers"]}
        works = {w["id"]: w for w in self.data["works"]}
        links = [(works[v["work_id"]], s) for v in self.data["versions"] for s in v["scores"]]
        links += [(w, s) for w in self.data["works"] for s in w.get("scores", [])]
        for work, score in links:
            with self.subTest(score=score["public_id"]):
                self.assertEqual(counts.get(score["public_id"]), 1)
                row = rows[score["public_id"]]
                name = composers[work["composer_id"]]["name"]
                credits = [row["composer"].split("/")[0].strip()]
                if row["composer"].startswith("Johann Sebastian Bach/巴赫、"):  # the Bach/Gounod Ave Maria
                    credits = [part.split("/")[0].strip() for part in row["composer"].split("、")]
                self.assertIn(name, [COMPOSER_SPELLINGS.get(c, c) for c in credits], row["composer"])
                if row["category"] == SECULAR_ORATORIO:
                    self.assertIn(work["genre"], {"oratorio", "oratorio-aria", "cantata", "chorus"})
                elif work["genre"] in SACRED_GENRES and score["role"] in {"contained", "complete"}:  # a sacred song in a volume, or a sacred cycle
                    self.assertIn(row["category"], SACRED_CATEGORIES | {"声乐套曲", "乐谱书/曲集"})
                elif work["genre"] in SACRED_GENRES:
                    self.assertIn(row["category"], SACRED_CATEGORIES)
                elif work["genre"] in SECULAR_CATEGORIES and score["role"] == "standalone":
                    self.assertEqual(row["category"], SECULAR_CATEGORIES[work["genre"]])
                elif row["category"] == "合唱作品" and score["role"] in {"contained", "complete"}:  # a set of part songs
                    self.assertIn(work["genre"], {"chorus", "song-collection", *SECULAR_CATEGORIES})  # incidental music too
                elif work["title_original"] == "Five Mystical Songs":
                    self.assertEqual(row["category"], "宗教声乐作品总谱")
                elif work["id"] == "rep-1344" and row["category"] == "合唱作品":
                    self.assertIn("Zion", row["title"])
                elif work["id"] == "rep-1271" and row["category"] == "合唱作品":  # Wolf's own choral version of his song
                    self.assertIn("Der Feuerreiter", row["title"])
                elif work["id"] == "rep-0239" and score["role"] == "excerpt":
                    self.assertEqual(row["category"], "合唱作品")
                    self.assertIn("Ineffabile ardore", row["title"])
                else:
                    self.assertIn(row["category"], {"艺术歌曲", "声乐套曲", "乐谱书/曲集"})
                number = (row.get("bilingual_title") or {}).get("catalog_number")
                if number and work.get("catalog_number"):
                    if score.get("role") == "contained":
                        # 「D. 957、D. 965A」 holds D. 957 No. 4 and D. 965A.
                        parts = number.split("、")
                        self.assertTrue(any(work["catalog_number"].startswith(p + " ") or (len(parts) > 1 and work["catalog_number"] == p)
                                            for p in parts), (number, work["catalog_number"]))
                    else:
                        self.assertEqual(number, work["catalog_number"])

    def test_sample_rows_keep_site_titles_and_languages(self):
        rows = {row["public_id"]: row for row in self.catalogue if row.get("public_id")}
        works = {w["id"]: w for w in self.data["works"]}
        names = {"it": "意大利语", "de": "德语", "fr": "法语", "ru": "俄语", "en": "英语", "zh": "汉语",
                 "cs": "捷克语", "la": "拉丁语", "ko": "韩语", "he": "希伯来语", "xh": "科萨语",
                 "hu": "匈牙利语", "da": "丹麦语", "no": "挪威语", "sv": "瑞典语", "es": "西班牙语",
                 "pl": "波兰语", "nl": "荷兰语", "fi": "芬兰语", "el": "希腊语", "oc": "奥克语", "arc": "阿拉米语",
                 "yi": "意第绪语", "gcf": "克里奥尔语", "wya": "休伦语",
                 "uk": "乌克兰语", "cu": "教会斯拉夫语", "is": "冰岛语", "ca": "加泰罗尼亚语", "gl": "加利西亚语", "eu": "巴斯克语", "pt": "葡萄牙语"}
        for version in self.data["versions"]:
            work = works[version["work_id"]]
            for score in version["scores"]:
                row = rows[score["public_id"]]
                with self.subTest(score=score["public_id"]):
                    if len(work["languages"]) > 1 and row["language"] == "多语种":
                        pass
                    elif work["genre"] == "oratorio-aria" and row["language"] != names[work["languages"][0]]:
                        # The catalogue files some of Handel's English arias as Italian and a Latin Credo aria as German;
                        # Mendelssohn wrote Elijah to German words for an English first performance.
                        self.assertIn((row["language"], work["languages"]), [("意大利语", ["en"]), ("德语", ["la"]), ("德语", ["en"])])
                    elif work["languages"]:  # 无词歌唱不填语言
                        self.assertEqual(row["language"], names[work["languages"][0]])
                    # Sacred scores keep their filed capitals, commas and apostrophes, and may have no Chinese title yet.
                    sacred = work["genre"] in SACRED_GENRES or work["id"] == "rep-1344"
                    plain = (lambda t: re.sub(r"[\W_]+", "", t).lower()) if sacred else (lambda t: t)
                    self.assertTrue(any(plain(t) in plain(row["title"]) for t in [work["title_original"], *work["aliases"]]), row["title"])
                    if not sacred or (work["title_zh_status"] != "provisional" and "/" in row["title"]):
                        self.assertIn(work["title_zh"], row["title"])
                    if version.get("key"):
                        self.assertEqual(row["tonality"].replace("调", ""), version["key"].replace(" ", "").replace("调", ""))

    def test_encyclopedia_correspondence_is_explicit_and_consistent(self):
        encyclopedia = {w["id"]: w for w in json.loads((ROOT / "encyclopedia/works.json").read_text(encoding="utf-8"))["works"]}
        composers = {c["id"]: c for c in self.data["composers"]}
        for work in self.data["works"]:
            target = work.get("encyclopedia_work_id")
            if not target:
                continue
            with self.subTest(work=work["id"]):
                entry = encyclopedia[target]
                self.assertEqual(entry["title_original"], work["title_original"])
                self.assertEqual(entry["composer_id"], composers[work["composer_id"]]["route_key"])
                self.assertEqual(entry.get("catalog_number"), work.get("catalog_number"))

    def test_unconfirmed_fields_stay_empty(self):
        for composer in self.data["composers"]:
            if composer["birth_year"] is not None:
                self.assertRegex(composer["birth_year_source"], r"^https://")
            if composer["route_key"] == "giulio-caccini":
                self.assertIsNone(composer["birth_year"])
        for work in self.data["works"]:
            self.assertIsNone(work["difficulty"])
            self.assertIsNone(work["original_scoring"])
            self.assertEqual(work["voices_designated"], [])
        for version in self.data["versions"]:
            for key in ("range_low", "range_high", "tessitura_low", "tessitura_high", "difficulty"):
                self.assertIsNone(version[key])
        # Tag-batch records are light: their years wait for a cited source.
        no_year = {w["title_original"] for w in self.data["works"]
                   if w["composition_year_start"] is None and not w.get("batch_id")}
        self.assertEqual(no_year, {"Amarilli, mia bella", "The vagabond"})

    def test_fixture_names_never_reach_formal_data(self):
        fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
        formal_text = "".join((DATA / f).read_text(encoding="utf-8") for f in ("works.json", "versions.json", "composers.json", "tags.json"))
        for work in fixture["works"]:
            self.assertNotIn(work["title_original"], formal_text)
        for composer in fixture["composers"]:
            self.assertNotIn(composer["name"], formal_text)
        self.assertNotIn("00000000-0000-4000-8000", formal_text)

    def test_page_assets_are_local_and_present(self):
        html = (MODULE / "index.html").read_text(encoding="utf-8")
        for ref in re.findall(r'(?:src|href)="([^"#?]+)', html):
            if ref.startswith(("http", "mailto:")) or ref == "index.html":
                continue
            with self.subTest(ref=ref):
                self.assertTrue((MODULE / ref).resolve().exists(), ref)
        for control in ('name="q"', 'data-field="composer"', 'data-field="author"', 'data-field="lang"',
                        'data-field="period"', 'name="year_from"', 'data-field="voice"', 'name="voice_source"',
                        'name="tag_mode"', 'name="sort"', 'data-view="home"', 'data-view="list"'):
            self.assertIn(control, html)
        self.assertIn("仅供教学参考", html)


if __name__ == "__main__":
    unittest.main()
