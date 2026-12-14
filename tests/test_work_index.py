"""Regression checks for reviewed work identities, independent of encyclopedia entries."""

import copy
import json
import shutil
import subprocess
import unittest
from pathlib import Path

from tools.encyclopedia_snapshot import validate_work_index


ROOT = Path(__file__).resolve().parents[1]
INDEX = json.loads((ROOT / "encyclopedia/works.json").read_text(encoding="utf-8"))


class WorkIndexTest(unittest.TestCase):
    def test_pilot_identities_and_resource_scope(self):
        validate_work_index(INDEX)
        works = {work["id"]: work for work in INDEX["works"]}
        rossini, verdi, cycle, song = (works[f"work-{i:04d}"] for i in range(1, 5))
        self.assertEqual(rossini["title_zh"], verdi["title_zh"])
        self.assertEqual([w["composer_id"] for w in (rossini, verdi)], ["gioachino-rossini", "giuseppe-verdi"])
        self.assertEqual([w["premiere_year"] for w in (rossini, verdi)], [1816, 1887])
        self.assertEqual((song["parent_id"], song["sequence"]), (cycle["id"], 1))
        self.assertEqual([w["catalog_number"] for w in (cycle, song)], ["D. 911", "D. 911 No. 1"])
        rows = {s["public_id"]: s for s in json.loads((ROOT / "data.json").read_text(encoding="utf-8-sig"))}
        expected = [
            (rossini, [2207, 2206, 2205], ["excerpt"] * 3),
            (verdi, [1790049742268, 1790049742405, *range(1847, 1840, -1)], ["complete"] + ["excerpt"] * 8),
            (cycle, [205, 206, 3226], ["complete"] * 3),
            (song, [3227], ["standalone"]),
        ]
        for work, ids, roles in expected:
            self.assertEqual([rows[s["public_id"]]["id"] for s in work["scores"]], ids)
            self.assertEqual([s["role"] for s in work["scores"]], roles)

    def test_winterreise_sequence_and_independent_scores(self):
        catalogue = json.loads((ROOT / "data.json").read_text(encoding="utf-8-sig"))
        rows = {row["public_id"]: row for row in catalogue}
        cycle = next(work for work in INDEX["works"] if work["id"] == "work-0003")
        songs = [w for w in INDEX["works"] if w.get("parent_id") == cycle["id"]]
        self.assertEqual([w["sequence"] for w in songs], list(range(1, 25)))
        linked = {s["public_id"] for s in cycle["scores"]}
        for position, song in enumerate(songs, 1):
            with self.subTest(position=position):
                self.assertEqual(song["id"], f"work-{position+3:04d}")
                self.assertEqual(song["composer_id"], "franz-schubert")
                self.assertEqual(song["kind"], "song")
                self.assertEqual(song["catalog_number"], f"D. 911 No. {position}")
                self.assertIn(f"D 911/{position}", song["aliases"])
                self.assertIn(f"Op. 89 No. {position}", song["aliases"])
                source = song["sources"][0]
                self.assertIn("Erste Abteilung" if position <= 12 else "Zweite Abteilung", source["citation"])
                self.assertTrue(source["citation"].endswith(song["title_original"]))
                self.assertEqual(len(song["scores"]), 1)
                score = song["scores"][0]
                self.assertEqual(score["role"], "standalone")
                self.assertNotIn(score["public_id"], linked)
                linked.add(score["public_id"])
                row = rows[score["public_id"]]
                self.assertEqual(row["work"], "Winterreise / 冬之旅, D. 911")
                title = row["bilingual_title"]
                self.assertEqual(title["original_title"], song["title_original"])
                self.assertEqual(title["title_zh"], song["title_zh"])
                self.assertEqual(title["catalog_number"], song["catalog_number"])
        self.assertEqual(len(linked), 27)

    def test_muellerin_sequence_and_editions(self):
        rows = {r["public_id"]: r for r in json.loads((ROOT / "data.json").read_text(encoding="utf-8-sig"))}
        cycle = next(w for w in INDEX["works"] if w["id"] == "work-0028")
        self.assertEqual((cycle["kind"], cycle["composer_id"], cycle["title_original"], cycle["catalog_number"]),
                         ("song-cycle", "franz-schubert", "Die schöne Müllerin", "D. 795"))
        songs = [w for w in INDEX["works"] if w.get("parent_id") == cycle["id"]]
        self.assertEqual([w["sequence"] for w in songs], list(range(1, 21)))
        # Two complete PDFs of the same printing. Only No. 9 has two standalone scores.
        expected = [[204, 2892], [2893], [2894], [2895], [2896], [2897], [2898], [2899], [2900],
                    [1794671047105, 1794671047104], [2901], [2902], [2903], [2904], [2905], [2906],
                    [2907], [2908], [2909], [2910], [2911]]
        linked = set()
        for i, work in enumerate([cycle, *songs]):
            with self.subTest(sequence=i):
                self.assertEqual(work["id"], f"work-{28+i:04d}")
                self.assertEqual(work["composer_id"], cycle["composer_id"])
                if i:
                    self.assertEqual(work["kind"], "song")
                    self.assertEqual(work["catalog_number"], f"D. 795 No. {i}")
                    self.assertIn(f"D 795/{i}", work["aliases"])
                    self.assertIn(f"Op. 25 No. {i}", work["aliases"])
                self.assertEqual([rows[s["public_id"]]["id"] for s in work["scores"]], expected[i])
                for score in work["scores"]:
                    self.assertEqual(score["role"], "standalone" if i else "complete")
                    self.assertTrue(score["edition_note"].strip())
                    row = rows[score["public_id"]]
                    linked.add(score["public_id"])
                    if i:
                        self.assertEqual(row["work"], "Die schöne Müllerin / 美丽的磨坊女, D. 795")
                    title = row["bilingual_title"]
                    self.assertEqual(title["original_title"], work["title_original"])
                    self.assertEqual(title["title_zh"], work["title_zh"])
                    self.assertEqual(title["catalog_number"], work["catalog_number"])
        self.assertEqual(len(linked), 23)
        self.assertIn("无分曲书签", cycle["scores"][0]["edition_note"])
        self.assertIn("20 首分曲书签", cycle["scores"][1]["edition_note"])
        self.assertIn("9023", songs[8]["scores"][0]["edition_note"])
        self.assertIn("8846", songs[8]["scores"][1]["edition_note"])

    def test_invalid_identity_relations_and_private_fields_are_rejected(self):
        for change in [
            {"id": "work-0001"}, {"parent_id": "work-0999"}, {"parent_id": "work-0004"},
            {"parent_id": "work-0002"}, {"sequence": 0}, {"composer_id": "giuseppe-verdi"},
            {"body": "draft"}, {"sources": []}, {"scores": [{"public_id": "3227", "role": "standalone"}]},
            {"scores": INDEX["works"][0]["scores"]}, {"scores": INDEX["works"][3]["scores"] * 2},
            {"scores": INDEX["works"][4]["scores"]},
            {"scores": [{**INDEX["works"][3]["scores"][0], "edition_note": " "}]},
            {"scores": [{**INDEX["works"][3]["scores"][0], "body": "draft"}]},
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                data = copy.deepcopy(INDEX)
                data["works"][3].update(change)
                validate_work_index(data)
        with self.assertRaises(ValueError):
            data = copy.deepcopy(INDEX)
            data["works"].append({**data["works"][3], "id": "work-9999", "scores": []})
            validate_work_index(data)

    @unittest.skipUnless(shutil.which("node"), "requires Node.js")
    def test_only_unambiguous_public_scores_from_the_right_composer_are_linked(self):
        subprocess.run(["node", "-e", r"""
const assert = require('node:assert/strict');
global.window = global;
require('./js/composer-index.js');
require('./js/encyclopedia-work-index.js');
const works = require('./encyclopedia/works.json').works;
const scores = require('./data.json');
const build = rows => EncyclopediaWorkIndex.buildIndex(works, rows);
const index = build(scores);
for (const w of works) assert.equal(index.get(w.id).links.length, w.scores.length);
const shuffled = EncyclopediaWorkIndex.buildIndex([...works].reverse(), scores);
const search = query => EncyclopediaWorkIndex.filterWorks([...index.values()], query).map(w=>w.id);
for (const [id, count, terms] of [
  ['work-0003', 24, ['Winterreise', '冬之旅', 'D911', 'Op. 89']],
  ['work-0028', 20, ['Die schöne Müllerin', '美丽的磨坊女', 'D795', 'Op. 25']],
]) {
  const children = index.get(id).children;
  assert.equal(children.length, count);
  const ids = children.map(w=>w.id);
  assert.deepEqual(shuffled.get(id).children.map(w=>w.id), ids);
  for (const song of children) {
    for (const term of [song.catalog_number, ...song.aliases, song.title_zh, song.title_original]) {
      assert.deepEqual(search(term), [song.id], term);
    }
  }
  for (const term of terms) assert.deepEqual(search(term), [id, ...ids], term);
}
assert.deepEqual(search('第9曲'), ['work-0012', 'work-0037']);
assert.deepEqual(search('美丽的磨坊女第9曲'), ['work-0037']);
assert.deepEqual(search('Danksagung am Bach'), ['work-0032']);
const versions = index.get('work-0037').links;
assert.equal(versions.length, 2);
assert.deepEqual(build([versions[1].row]).get('work-0037').links.map(l=>l.row), [versions[1].row]);
assert.deepEqual(search('Otello'), ['work-0001','work-0002']);
const songs = index.get('work-0003').children;
const songRow = songs[11].links[0].row;
const wrongNumber = {...songRow, bilingual_title:{...songRow.bilingual_title, catalog_number:'D. 620'}};
assert.equal(build([wrongNumber]).get(songs[11].id).links.length,0);
const original = index.get('work-0001').links[0].row;
const replacement = {...original, title:'renamed', composer:'Giaochino Rossini'};
assert.equal(build([replacement]).get('work-0001').links[0].row.title, 'renamed');
for (const rows of [[], [original, original], [{...original, composer:'Giuseppe Verdi/威尔第'}],
    [{...original, public_id:'unreviewed'}]]) {
    assert.equal(build(rows).get('work-0001').links.length, 0);
}
"""], check=True, cwd=ROOT)
