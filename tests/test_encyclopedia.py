import copy
import io
import json
import tempfile
import unittest
from collections import defaultdict
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch
from unicodedata import normalize
from uuid import UUID

from tools import build_pages
from tools.encyclopedia import DEFAULT_CATEGORIES, main
from tools.encyclopedia_export import snapshot, write_snapshot
from tools.encyclopedia_snapshot import validate_category_rows, validate_public_directory, validate_snapshot
from tools.encyclopedia_store import EncyclopediaError, EncyclopediaStore, load_categories, read_json


A, B, C = (str(UUID(int=number)) for number in (1, 2, 3))
SCORE, LITERATURE = (str(UUID(int=number)) for number in (4, 5))


def bundle(identifier, slug, **changes):
    return {"entry": {"id": identifier, "slug": slug, "type": "study", "title_zh": slug,
                      "category_ids": ["studies"], **changes}}


class EncyclopediaTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="maotong-encyclopedia-test-")
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.path = self.root / "private.sqlite3"
        self.categories = load_categories(DEFAULT_CATEGORIES)
        self.store = EncyclopediaStore(self.path, self.categories)

    def publish(self, identifier, revision=1):
        self.store.transition("submit", identifier, revision)
        self.store.transition("approve", identifier, revision, reviewer="测试审核人")
        self.store.transition("publish", identifier, revision)

    def test_composer_profile_is_versioned_and_private_until_publication(self):
        work = dict(id="song", title_original="Sample", title_zh=None, translation_status="pending",
                    status="manuscript", category_ids=["baroque"], score_ids=[SCORE])
        section = dict(id="genre", label="分类", works=[work])
        work["repertoire_id"] = "rep-0042"
        book = dict(id="album", title_zh="测试", title_original="Test", note="资料", sections=[section],
                    repertoire_id="rep-0041")
        profile = dict(key="test-person", facts=[], timeline=[], people=[], collections=[book])
        item = bundle(A, "profile", type="composer", status="draft", composer=profile, body="{{catalogue}}")
        self.store.import_entry(item)
        self.store.transition("list", A, 1)
        self.assertNotIn("composer", snapshot(self.store)["entries"][0])
        self.publish(A)
        self.assertEqual(snapshot(self.store)["entries"][0]["composer"], profile)
        with self.assertRaises(EncyclopediaError):
            self.store.import_entry(bundle(B, "duplicate", type="composer", composer=profile))
        item["entry"]["revision"] = 1
        for field, value in (("id", "genre"), ("status", "unknown"), ("category_ids", ["missing"]),
                             ("related_ids", ["missing"]), ("premiere_year", "1601"),
                             ("repertoire_id", "rep-0042&other=1")):
            bad = copy.deepcopy(item)
            bad["entry"]["composer"]["collections"][0]["sections"][0]["works"][0][field] = value
            with self.subTest(field=field), self.assertRaises(EncyclopediaError):
                self.store.import_entry(bad, update=True)
        section["links"] = ["missing"]
        with self.assertRaises(EncyclopediaError):
            self.store.import_entry(item, update=True)
        del section["links"]
        work["title_original"] = "Private change"
        self.store.import_entry(item, update=True)
        self.assertNotIn("Private change", json.dumps(snapshot(self.store)))

    def test_create_update_dry_run_and_multiple_categories(self):
        original = bundle(A, "fixture", category_ids=["studies", "history", "guided-listening"])
        self.assertEqual(self.store.import_entry(original, dry_run=True)["status"], "planned")
        self.assertFalse(self.path.exists())
        self.store.import_entry(original)
        with self.assertRaisesRegex(EncyclopediaError, "ID 已存在"):
            self.store.import_entry(original)
        with self.assertRaisesRegex(EncyclopediaError, "slug"):
            self.store.import_entry(bundle(B, "fixture"))
        edited = bundle(A, "new-slug", revision=1, title_zh="测试标题", category_ids=original["entry"]["category_ids"])
        self.assertEqual(self.store.import_entry(edited, update=True, dry_run=True)["revision"], 2)
        self.assertEqual(self.store.show(A)["slug"], "fixture")
        self.store.import_entry(edited, update=True)
        self.assertEqual(self.store.show(A)["id"], A)
        self.assertEqual(self.store.show(A)["category_ids"], original["entry"]["category_ids"])
        with self.assertRaisesRegex(EncyclopediaError, "revision"):
            self.store.import_entry(edited, update=True)

    def test_bad_input_keeps_working_version_and_bibliography(self):
        self.store.import_entry(bundle(A, "fixture"))
        variants = (
            ({"category_ids": ["missing"]}, "分类不存在"),
            ({"status": "published"}, "建设状态"),
            ({"reviewer": "未授权署名"}, "审核人"),
            ({"references": [{"id": "missing"}]}, "引文不存在"),
            ({"relations": [{"target_id": B, "relation_type": "influenced"}]}, "目标不存在"),
            ({"relations": [{"target_id": A, "relation_type": "part_of"}]}, "自关联"),
        )
        for fields, message in variants:
            with self.subTest(fields=fields), self.assertRaisesRegex(EncyclopediaError, message):
                invalid = bundle(A, "updated", revision=1, **fields)
                invalid["bibliography"] = [{"id": "untouched", "title": "测试书目", "type": "book"}]
                self.store.import_entry(invalid, update=True)
        self.assertEqual(self.store.show(A)["revision"], 1)
        with self.store.database() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM bibliography").fetchone()[0], 0)

    def test_public_list_has_no_working_metadata_or_body(self):
        original = bundle(A, "test-draft", title_zh="可公开测试名称", body="PRIVATE_BODY",
                          summary="PRIVATE_SUMMARY", aliases=["PRIVATE_ALIAS"],
                          author="PRIVATE_AUTHOR", tags=["PRIVATE_TAG"])
        self.store.import_entry(original)
        self.assertEqual(snapshot(self.store)["entries"], [])
        self.store.transition("list", A, 1)
        newer = bundle(A, "test-draft", revision=1, status="researching", title_zh="PRIVATE_TITLE", body="PRIVATE_MORE")
        self.store.import_entry(newer, update=True)
        self.store.transition("submit", A, 2)
        listed = snapshot(self.store)["entries"]
        self.assertEqual(listed, [{"id": A, "type": "study", "title_zh": "可公开测试名称", "title_en": "",
                                   "category_ids": ["studies"], "status": "review"}])
        self.assertNotIn("PRIVATE", json.dumps(listed))
        self.store.transition("approve", A, 2, reviewer="测试审核人")
        self.assertEqual(snapshot(self.store)["entries"], listed)
        contaminated = {"schema_version": 1, "entries": [{**listed[0], "body_html": "PRIVATE_BODY"}]}
        with self.assertRaisesRegex(ValueError, "仅可导出"):
            validate_snapshot(contaminated, self.categories)

    def test_approval_binds_one_revision_and_keeps_previous_public_copy(self):
        self.store.import_entry(bundle(A, "fixture", body="## 版本一\n\n通过审核"))
        with self.assertRaises(EncyclopediaError):
            self.store.transition("publish", A, 1)
        self.publish(A)
        public = snapshot(self.store)
        edited = bundle(A, "renamed", revision=1, body="## 版本二\n\n修订正文")
        self.assertEqual(self.store.import_entry(edited, update=True)["status"], "revision")
        self.assertEqual(snapshot(self.store), public)
        self.store.transition("submit", A, 2)
        self.store.transition("approve", A, 2, reviewer="测试审核人")
        self.assertEqual(snapshot(self.store), public)
        edited["entry"].update(revision=2, body="## 版本三\n\n新的修订")
        self.store.import_entry(edited, update=True)
        with self.assertRaisesRegex(EncyclopediaError, "修订已变更"):
            self.store.transition("publish", A, 2)
        self.store.transition("submit", A, 3)
        with self.assertRaisesRegex(EncyclopediaError, "通过审核"):
            self.store.transition("publish", A, 3)
        self.assertEqual(snapshot(self.store), public)
        self.store.transition("approve", A, 3, reviewer="测试审核人")
        self.store.transition("publish", A, 3)
        entry = snapshot(self.store)["entries"][0]
        self.assertEqual((entry["id"], entry["revision"]), (A, 3))
        self.assertIn("版本三", entry["body_html"])
        self.assertNotIn("版本二", entry["body_html"])

    def test_directed_and_symmetric_edges_shared_references_resources(self):
        self.store.import_entry(bundle(B, "target", body="测试目标正文"))
        self.store.import_entry(bundle(C, "private", body="未公开"))
        self.store.transition("list", C, 1)
        edges = [{"target_id": B, "relation_type": "influenced", "description": "测试说明", "reference_ids": ["ref"]},
                 {"target_id": B, "relation_type": "related_to"},
                 {"target_id": C, "relation_type": "compared_with", "description": "PRIVATE_RELATION"}]
        source = bundle(A, "source", relations=edges, body="测试来源正文",
                        references=[{"id": "ref", "page": "12"}],
                        resources=[{"type": "score", "target_id": SCORE, "title": "测试乐谱"},
                                   {"type": "literature", "target_id": LITERATURE, "title": "测试文献"}])
        source["bibliography"] = [{"id": "ref", "type": "book", "title": "测试著录", "literature_id": LITERATURE,
                                   "author": [{"family": "Test", "given": "Writer"}], "year": 2000}]
        self.store.import_entry(source)
        with self.assertRaisesRegex(EncyclopediaError, "重复关系"):
            self.store.import_entry(bundle(A, "source", revision=1, relations=[edges[0], edges[0]]), update=True)
        with self.assertRaisesRegex(EncyclopediaError, "对称关系只录一侧"):
            self.store.import_entry(bundle(B, "target", revision=1, relations=[{"target_id": A, "relation_type": "related_to"}]), update=True)
        with self.assertRaisesRegex(EncyclopediaError, "已被另一条记录使用"):
            conflict = bundle(B, "target", revision=1)
            conflict["bibliography"] = [{"id": "ref", "type": "book", "title": "冲突记录"}]
            self.store.import_entry(conflict, update=True)
        self.publish(A)
        before = snapshot(self.store)["entries"][0]
        self.assertEqual(before["relations"], [])
        self.assertNotIn("url", before["resources"][0])
        self.store.import_entry(bundle(B, "target", revision=1, body="测试目标正文", references=[{"id": "ref", "page": "28"}]), update=True)
        self.publish(B, 2)
        catalog = {"scores": [{"public_id": SCORE}], "literature": {"documents": [{"id": LITERATURE}]}}
        output = snapshot(self.store, catalog)
        first, second, _ = output["entries"]
        self.assertEqual([(edge["entry_id"], edge["label"]) for edge in first["relations"]], [(B, "影响"), (B, "相关")])
        self.assertEqual([(edge["entry_id"], edge["label"]) for edge in second["reverse_relations"]], [(A, "受其影响"), (A, "相关")])
        self.assertEqual(first["references"][0]["locator"], "12")
        self.assertEqual(second["references"][0]["locator"], "28")
        self.assertEqual(first["references"][0]["id"], second["references"][0]["id"])
        self.assertNotIn("PRIVATE_RELATION", json.dumps(output))
        self.assertEqual(first["resources"][0]["url"], f"../index.html?score={SCORE}")
        self.assertEqual(first["references"][0]["catalog_url"], f"../literature.html?document={LITERATURE}#literatureResults")
        mutated = copy.deepcopy(output)
        mutated["entries"][0]["relations"][0]["entry_id"] = C
        with self.assertRaisesRegex(ValueError, "未发布"):
            validate_snapshot(mutated, self.categories)

    def test_markdown_headings_tables_and_safe_links(self):
        body = ("    indented code\n\n# 测试 **标题**\n\n|甲|乙|\n|--|--|\n|一|二|\n\n"
                "[公开链接](https://example.com/)\n\n![占位](https://example.com/fixture.png)\n\n"
                "<em>原始 HTML</em>\n\n[无效链接](file:///local)")
        self.store.import_entry(bundle(A, "markdown", body=body))
        self.publish(A)
        entry = snapshot(self.store)["entries"][0]
        self.assertNotIn("body", entry)
        self.assertIn("<pre><code>indented code", entry["body_html"])
        self.assertEqual(entry["toc"], [{"id": "entry-heading-1", "title": "测试 标题", "level": 2}])
        self.assertIn('<h2 id="entry-heading-1">', entry["body_html"])
        self.assertIn("测试 <strong>标题</strong>", entry["body_html"])
        self.assertIn("<table>", entry["body_html"])
        self.assertIn('href="https://example.com/"', entry["body_html"])
        self.assertIn("&lt;em&gt;原始 HTML&lt;/em&gt;", entry["body_html"])
        self.assertNotIn('href="file:', entry["body_html"])
        self.assertNotIn("<img ", entry["body_html"])

    def test_cli_and_private_database_exclusion(self):
        source = self.root / "entry.json"
        source.write_text(json.dumps(bundle(A, "fixture")), encoding="utf-8")
        markdown = self.root / "article.md"
        markdown.write_text("## 测试", encoding="utf-8")
        args = ["--database", str(self.path)]
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main([*args, "import", str(source), "--body", str(markdown)]), 0)
            self.assertEqual(json.loads(output.getvalue())["revision"], 1)
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main([*args, "show", A, "--for-update"]), 0)
        candidate = json.loads(output.getvalue())
        self.assertNotIn("reviewer", candidate["entry"])
        self.assertEqual(candidate["entry"]["body"], "## 测试")
        self.store.import_entry(candidate, update=True)
        with redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(main(["--database", str(build_pages.ROOT / "private.sqlite3"), "show", A]), 1)
        self.assertIn("站点目录之外", errors.getvalue())
        public = self.root / "entries.json"
        write_snapshot(public, snapshot(self.store))
        self.assertEqual(read_json(public)["entries"], [])

    def test_build_reuses_all_existing_categories_and_public_assets(self):
        categories = read_json(DEFAULT_CATEGORIES)["categories"]
        roots = {category["id"] for category in categories if not category.get("parent_id")}
        self.assertEqual(len(roots), 8)
        self.assertEqual(sum(category.get("parent_id") in roots for category in categories), 56)
        output = self.root / "dist"
        with patch.object(build_pages, "OUTPUT", output), redirect_stdout(io.StringIO()):
            build_pages.build()
        validate_public_directory(output / "encyclopedia")
        self.assertEqual(build_pages.read_catalog(output), read_json(build_pages.ROOT / "data.json"))
        for filename in ("index.html", "literature.html", "literature.json",
                         "js/app.js", "js/catalog-source.js", "js/literature.js", "js/score-comments.js",
                         "js/composer-index.js", "js/encyclopedia-composer-works.js",
                         "encyclopedia/mind-map.css", "encyclopedia/mind-map.js"):
            self.assertEqual((output / filename).read_bytes(), (build_pages.ROOT / filename).read_bytes())
        for filename in ("private.sqlite3", "tools", "docs"):
            self.assertFalse((output / filename).exists())

    def test_medieval_directory_and_multi_category_entry(self):
        categories = read_json(DEFAULT_CATEGORIES)["categories"]
        medieval = next(category for category in categories if category["id"] == "medieval")
        self.assertEqual(medieval["parent_id"], "history")
        self.assertTrue(medieval["directory_note"])
        children = sorted(
            (category for category in categories if category.get("parent_id") == "medieval"),
            key=lambda category: category["sort_order"],
        )
        self.assertEqual([category["id"] for category in children], [
            "medieval-sacred-monophony", "medieval-secular-monophony", "early-polyphony",
            "ars-antiqua", "ars-nova", "italian-trecento", "ars-subtilior",
        ])
        self.assertEqual([category["sort_order"] for category in children], list(range(1, 8)))
        for child in children:
            self.assertEqual(child["status"], "planned")
            self.assertTrue(all(child[key] for key in ("name_zh", "name_en", "description")))
        ids = ["ars-antiqua", "early-polyphony"]
        self.store.import_entry(bundle(A, "medieval-fixture", category_ids=ids))
        self.assertEqual(self.store.show(A)["category_ids"], ids)
        self.assertEqual(snapshot(self.store)["entries"], [])

    def test_renaissance_directory_and_multi_category_entry(self):
        categories = read_json(DEFAULT_CATEGORIES)["categories"]
        children = sorted(
            (category for category in categories if category.get("parent_id") == "renaissance"),
            key=lambda category: category["sort_order"],
        )
        self.assertEqual([category["id"] for category in children], [
            "early-english-renaissance", "burgundian-school", "franco-flemish-school", "roman-school",
            "venetian-school", "italian-madrigal-tradition", "french-chanson-tradition",
            "iberian-renaissance", "tudor-music", "german-renaissance", "renaissance-instrumental",
        ])
        self.assertEqual([category["sort_order"] for category in children], list(range(1, 12)))
        for child in children:
            self.assertEqual(child["status"], "planned")
            self.assertTrue(all(child[key] for key in ("name_zh", "name_en", "description")))
        ids = ["early-english-renaissance", "tudor-music"]
        self.store.import_entry(bundle(A, "renaissance-fixture", category_ids=ids))
        self.assertEqual(self.store.show(A)["category_ids"], ids)
        self.assertEqual(snapshot(self.store)["entries"], [])

    def test_baroque_directory_and_multi_category_entry(self):
        categories = read_json(DEFAULT_CATEGORIES)["categories"]
        children = sorted(
            (category for category in categories if category.get("parent_id") == "baroque"),
            key=lambda category: category["sort_order"],
        )
        self.assertEqual([category["id"] for category in children], [
            "early-italian-baroque", "venetian-opera", "roman-baroque-sacred", "neapolitan-opera-school",
            "italian-baroque-instrumental", "french-baroque-court-opera", "french-baroque-sacred",
            "french-baroque-instrumental", "lutheran-baroque", "central-european-catholic-baroque",
            "german-baroque-instrumental", "english-baroque", "iberian-baroque", "baroque-classical-transition",
        ])
        self.assertEqual([category["sort_order"] for category in children], list(range(1, 15)))
        for child in children:
            self.assertEqual(child["status"], "planned")
            self.assertTrue(all(child[key] for key in ("name_zh", "name_en", "description")))
        ids = ["baroque-classical-transition", "classical"]
        self.store.import_entry(bundle(A, "baroque-fixture", category_ids=ids))
        self.assertEqual(self.store.show(A)["category_ids"], ids)
        self.assertEqual(snapshot(self.store)["entries"], [])

    def test_classical_directory_and_multi_category_entry(self):
        categories = read_json(DEFAULT_CATEGORIES)["categories"]
        children = sorted(
            (category for category in categories if category.get("parent_id") == "classical"),
            key=lambda category: category["sort_order"],
        )
        self.assertEqual([category["id"] for category in children], [
            "galant-style", "empfindsamer-stil", "mannheim-school", "berlin-school-north-german",
            "viennese-classicism", "sturm-und-drang", "european-classical-instrumental",
            "classical-opera-seria", "classical-opera-buffa", "classical-opera-comique",
            "classical-singspiel", "gluck-operatic-reform", "french-revolutionary-opera",
            "classical-sacred-oratorio", "classical-song-traditions", "classical-romantic-transition",
        ])
        self.assertEqual([category["sort_order"] for category in children], list(range(1, 17)))
        for child in children:
            self.assertEqual(child["status"], "planned")
            self.assertTrue(all(child[key] for key in ("name_zh", "name_en", "description")))
        ids = ["galant-style", "baroque-classical-transition"]
        self.store.import_entry(bundle(A, "classical-fixture", category_ids=ids))
        self.assertEqual(self.store.show(A)["category_ids"], ids)
        self.assertEqual(snapshot(self.store)["entries"], [])

    def test_romantic_directory_and_multi_category_entry(self):
        categories = read_json(DEFAULT_CATEGORIES)["categories"]
        children = sorted(
            (category for category in categories if category.get("parent_id") == "romantic"),
            key=lambda category: category["sort_order"],
        )
        self.assertEqual([category["id"] for category in children], [
            "early-romanticism", "middle-romanticism", "late-romanticism", "new-german-school",
            "brahms-classical-tradition", "german-romantic-opera", "wagner-music-drama",
            "italian-bel-canto-opera", "verdi-italian-opera", "french-grand-opera", "french-lyric-opera",
            "nineteenth-century-operetta", "german-lied", "french-melodie", "romantic-piano-music",
            "program-music-symphonic-poem", "franck-school-french-revival", "nineteenth-century-nationalism",
            "russian-romanticism-conservatory", "romantic-sacred-choral", "romantic-ballet",
        ])
        self.assertEqual([category["sort_order"] for category in children], list(range(1, 22)))
        for child in children:
            self.assertEqual(child["status"], "planned")
            self.assertTrue(all(child[key] for key in ("name_zh", "name_en", "description")))
        ids = ["russian-romanticism-conservatory", "nineteenth-century-nationalism"]
        self.store.import_entry(bundle(A, "romantic-fixture", category_ids=ids))
        self.assertEqual(self.store.show(A)["category_ids"], ids)
        self.assertEqual(snapshot(self.store)["entries"], [])

    def test_german_lied_shares_one_sourced_directory_across_five_routes(self):
        rows = read_json(DEFAULT_CATEGORIES)["categories"]
        by_id = {row["id"]: row for row in rows}
        self.assertEqual(by_id["german-lied"]["parent_id"], "romantic")
        self.assertTrue(by_id["german-lied"]["inline_directory"])
        self.assertTrue(by_id["german-lied"]["show_child_sources"])
        self.assertEqual(
            {row["parent_id"] for row in rows if row.get("target_id") == "german-lied"},
            {"genre-specific-styles", "melody-syntax", "vocal-writing", "solo-ensemble-vocal"},
        )
        children = sorted((row for row in rows if row.get("parent_id") == "german-lied"),
                          key=lambda row: row["sort_order"])
        expected = [
            ("music-poetry-relations", "诗歌与音乐的关系"),
            ("vocal-text-prosody", "歌词韵律与语言重音"),
            ("strophic-through-composed", "分节形式与通作形式"),
            ("lied-piano-imagery", "钢琴声部与音乐意象"),
            ("lied-ballad-voices", "叙事歌中的人物与叙事视角"),
            ("lied-same-poem-settings", "同一诗歌的不同谱曲"),
            ("song-cycle-genre", "声乐套曲"),
            ("lied-performance-spaces", "家庭音乐与公共音乐会"),
        ]
        self.assertEqual([row["sort_order"] for row in children], list(range(1, 9)))
        self.assertEqual(sum("target_id" in row for row in children), 4)
        for row, (target, name) in zip(children, expected):
            with self.subTest(node=row["id"]):
                self.assertEqual(row.get("target_id", row["id"]), target)
                self.assertEqual(by_id[target]["name_zh"], name)
                self.assertTrue(by_id[target]["name_en"] and row["description"] and row["sources"])
                self.assertIn(target, self.store.categories)
                if "target_id" in row:
                    self.assertNotIn(row["id"], self.store.categories)
                    self.assertFalse({"name_zh", "name_en", "status"} & row.keys())
                else:
                    self.assertEqual(row["status"], "planned")

    def test_rescue_opera_translation_keeps_classical_route(self):
        categories = read_json(DEFAULT_CATEGORIES)["categories"]
        opera = next(category for category in categories if category["id"] == "french-revolutionary-opera")
        self.assertEqual(opera["parent_id"], "classical")
        self.assertEqual(opera["name_zh"], "法国革命时期歌剧与拯救歌剧")
        self.assertEqual(opera["name_en"], "French Revolutionary Opera & Rescue Plots")
        self.assertIn("拯救情节", opera["description"])

    def test_fin_de_siecle_directory_and_cross_period_entry(self):
        categories = read_json(DEFAULT_CATEGORIES)["categories"]
        parent = next(category for category in categories if category["id"] == "fin-de-siecle")
        self.assertEqual((parent["parent_id"], parent["start_year"], parent["end_year"]), ("history", 1880, 1920))
        children = sorted(
            (category for category in categories if category.get("parent_id") == "fin-de-siecle"),
            key=lambda category: category["sort_order"],
        )
        self.assertEqual([category["id"] for category in children], [
            "post-wagnerianism", "fin-de-siecle-symphonic", "fin-de-siecle-decadence", "giovane-scuola",
            "operatic-verismo", "musical-impressionism", "musical-symbolism", "fin-de-siecle-french-melodie",
            "russian-musical-mysticism", "russian-late-romantic-traditions", "early-expressionism",
            "free-atonality", "young-poland-music", "english-musical-renaissance",
            "emergence-english-pastoralism", "nordic-national-romanticism", "emergence-folk-modernism",
        ])
        self.assertEqual([category["sort_order"] for category in children], list(range(1, 18)))
        for child in children:
            self.assertEqual(child["status"], "planned")
            self.assertTrue(all(child[key] for key in ("name_zh", "name_en", "description")))
        ids = ["russian-late-romantic-traditions", "russian-romanticism-conservatory"]
        self.store.import_entry(bundle(A, "cross-period-fixture", category_ids=ids))
        self.assertEqual(self.store.show(A)["category_ids"], ids)
        self.assertEqual(snapshot(self.store)["entries"], [])

    def test_early_20th_century_directory_and_cross_period_entry(self):
        categories = read_json(DEFAULT_CATEGORIES)["categories"]
        parent = next(category for category in categories if category["id"] == "early-20th-century")
        self.assertEqual((parent["parent_id"], parent["start_year"], parent["end_year"]), ("history", 1900, 1945))
        children = sorted(
            (category for category in categories if category.get("parent_id") == parent["id"]),
            key=lambda category: category["sort_order"],
        )
        self.assertEqual([category["id"] for category in children], [
            "modern-musical-nationalism", "english-pastoral-music", "central-eastern-european-folk-modernism",
            "modern-spanish-national-music", "american-national-vernacular-music", "latin-american-national-music",
            "second-viennese-school", "twelve-tone-music", "neoclassicism", "les-six", "generazione-dell-ottanta",
            "neue-sachlichkeit", "gebrauchsmusik", "musical-primitivism", "musical-futurism", "microtonal-music",
            "early-experimental-electronic-music", "jazz-art-music-interaction", "soviet-musical-avant-garde",
            "socialist-realism-music", "early-20th-century-tonal-traditions", "early-20th-century-modernist-opera",
        ])
        self.assertEqual([category["sort_order"] for category in children], list(range(1, 23)))
        for child in children:
            self.assertEqual(child["status"], "planned")
            self.assertTrue(all(child[key] for key in ("name_zh", "name_en", "description")))
        ids = ["english-pastoral-music", "emergence-english-pastoralism"]
        self.store.import_entry(bundle(A, "early-20th-century-fixture", category_ids=ids))
        self.assertEqual(self.store.show(A)["category_ids"], ids)
        self.assertEqual(snapshot(self.store)["entries"], [])

    def test_postwar_directory_and_cross_period_entry(self):
        categories = read_json(DEFAULT_CATEGORIES)["categories"]
        parent = next(category for category in categories if category["id"] == "postwar-contemporary")
        self.assertEqual((parent["parent_id"], parent["start_year"], parent["end_year"]), ("history", 1945, None))
        children = sorted(
            (category for category in categories if category.get("parent_id") == parent["id"]),
            key=lambda category: category["sort_order"],
        )
        self.assertEqual([category["id"] for category in children], [
            "postwar-serialism", "darmstadt-traditions", "aleatoric-indeterminacy", "american-experimental-music",
            "polish-sonorism", "sound-mass-micropolyphony", "spectral-music", "musique-concrete",
            "electronic-electroacoustic-music", "computer-music", "american-minimalism", "postminimalism",
            "holy-minimalism", "polystylism-collage", "musical-eclecticism", "neo-romanticism", "new-tonality",
            "new-simplicity", "new-complexity", "messiaen-religious-modernism", "modern-british-opera",
            "contemporary-opera-music-theatre", "intercultural-music-globalization", "sound-art-intermedia",
        ])
        self.assertEqual([category["sort_order"] for category in children], list(range(1, 25)))
        for child in children:
            self.assertEqual(child["status"], "planned")
            self.assertTrue(all(child[key] for key in ("name_zh", "name_en", "description")))
        ids = ["messiaen-religious-modernism", "early-20th-century"]
        self.store.import_entry(bundle(A, "cross-war-period-fixture", category_ids=ids))
        self.assertEqual(self.store.show(A)["category_ids"], ids)
        self.assertEqual(snapshot(self.store)["entries"], [])

    def test_category_tree_integrity_and_music_history_counts(self):
        categories = read_json(DEFAULT_CATEGORIES)["categories"]
        index = {category["id"]: category for category in categories}
        self.assertEqual(len(index), len(categories))
        siblings = defaultdict(list)
        for category in categories:
            self.assertRegex(category["id"], r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
            siblings[category.get("parent_id")].append(category)
            path = {category["id"]}
            parent = category.get("parent_id")
            while parent is not None:
                self.assertIn(parent, index)
                self.assertNotIn(parent, path)
                path.add(parent)
                parent = index[parent].get("parent_id")

        for parent, children in siblings.items():
            for field in ("name_zh", "name_en"):
                names = [
                    normalize("NFKC", category.get(field, index.get(category.get("target_id"), {}).get(field, "")))
                    .casefold().strip()
                    for category in children
                ]
                self.assertTrue(all(names))
                self.assertEqual(len(set(names)), len(names), (parent, field))
            if parent is not None:
                self.assertEqual(sorted(category["sort_order"] for category in children), list(range(1, len(children) + 1)))

        expected = {
            "medieval": 7, "renaissance": 11, "baroque": 14, "classical": 16,
            "romantic": 21, "fin-de-siecle": 17, "early-20th-century": 22, "postwar-contemporary": 24,
        }
        periods = sorted(siblings["history"], key=lambda period: period["sort_order"])
        self.assertEqual([period["id"] for period in periods], list(expected))
        counts = {period["id"]: len(siblings[period["id"]]) for period in periods}
        self.assertEqual(counts, expected)
        self.assertEqual(sum(counts.values()), 132)

    def test_aesthetic_movements_has_nine_categories_and_eight_references(self):
        rows = read_json(DEFAULT_CATEGORIES)["categories"]
        index = {row["id"]: row for row in rows}
        children = sorted(
            (row for row in rows if row.get("parent_id") == "aesthetic-movements"),
            key=lambda row: row["sort_order"],
        )
        self.assertEqual([(row["id"], row.get("target_id")) for row in children], [
            ("aesthetic-classicism", None), ("aesthetic-romanticism", None), ("artistic-realism", None),
            ("artistic-naturalism", None), ("aesthetic-ref-verismo", "operatic-verismo"),
            ("aesthetic-ref-symbolism", "musical-symbolism"), ("aesthetic-ref-impressionism", "musical-impressionism"),
            ("artistic-decadence", None), ("artistic-aestheticism", None), ("musical-expressionism", None),
            ("musical-modernism", None), ("aesthetic-ref-futurism", "musical-futurism"),
            ("aesthetic-ref-primitivism", "musical-primitivism"), ("aesthetic-ref-neoclassicism", "neoclassicism"),
            ("aesthetic-ref-neue-sachlichkeit", "neue-sachlichkeit"),
            ("aesthetic-ref-socialist-realism", "socialist-realism-music"), ("musical-postmodernism", None),
        ])
        self.assertEqual([row["sort_order"] for row in children], list(range(1, 18)))
        for row in children:
            if "target_id" in row:
                target = index[row["target_id"]]
                self.assertIn(target["parent_id"], {"fin-de-siecle", "early-20th-century"})
                self.assertNotIn("status", row)
                self.assertNotIn(row["id"], self.store.categories)
            else:
                self.assertEqual(row["status"], "planned")
                self.assertTrue(row["description"])
        with self.assertRaisesRegex(EncyclopediaError, "分类不存在"):
            self.store.import_entry(bundle(A, "alias-fixture", category_ids=["aesthetic-ref-verismo"]))
        self.store.import_entry(bundle(A, "category-fixture", category_ids=["operatic-verismo", "artistic-realism"]))

    def test_regional_traditions_reuse_existing_categories_and_have_sources(self):
        rows = read_json(DEFAULT_CATEGORIES)["categories"]
        parent_id = "national-regional-traditions"
        children = sorted(
            (row for row in rows if row.get("parent_id") == parent_id),
            key=lambda row: row["sort_order"],
        )
        self.assertEqual([(row["id"], row.get("target_id")) for row in children], [
            ("regional-ref-nineteenth-century-nationalism", "nineteenth-century-nationalism"),
            ("regional-ref-iberian-renaissance", "iberian-renaissance"),
            ("regional-ref-iberian-baroque", "iberian-baroque"),
            ("regional-ref-russian-romanticism", "russian-romanticism-conservatory"),
            ("regional-ref-nordic-national-romanticism", "nordic-national-romanticism"),
            ("regional-ref-english-musical-renaissance", "english-musical-renaissance"),
            ("regional-ref-english-pastoral-music", "english-pastoral-music"),
            ("regional-ref-central-eastern-european-folk-modernism", "central-eastern-european-folk-modernism"),
            ("regional-ref-modern-spanish-national-music", "modern-spanish-national-music"),
            ("regional-ref-american-national-vernacular-music", "american-national-vernacular-music"),
            ("regional-ref-latin-american-national-music", "latin-american-national-music"),
            ("twentieth-century-chinese-art-music", None),
            ("twentieth-century-japanese-art-music", None),
            ("regional-ref-intercultural-music-globalization", "intercultural-music-globalization"),
        ])
        self.assertEqual([row["sort_order"] for row in children], list(range(1, 15)))
        index = {row["id"]: row for row in rows}
        self.assertEqual(index[parent_id]["parent_id"], "styles")
        self.assertTrue(index[parent_id]["sources"])
        parent_ids = {row.get("parent_id") for row in rows}
        for row in children:
            self.assertNotIn(row["id"], parent_ids)
            self.assertTrue(row["description"])
            self.assertTrue(row["sources"])
            if "target_id" in row:
                target = index[row["target_id"]]
                self.assertEqual(index[target["parent_id"]]["parent_id"], "history")
                self.assertNotIn(row["id"], self.store.categories)
            else:
                self.assertEqual(row["status"], "planned")
                self.assertIn(row["id"], self.store.categories)

    def test_composer_groups_reuse_history_categories_and_identify_group_types(self):
        rows = read_json(DEFAULT_CATEGORIES)["categories"]
        parent_id = "composer-groups-schools"
        children = sorted(
            (row for row in rows if row.get("parent_id") == parent_id),
            key=lambda row: row["sort_order"],
        )
        self.assertEqual([(row["id"], row.get("target_id")) for row in children], [
            ("groups-ref-burgundian-school", "burgundian-school"),
            ("groups-ref-franco-flemish-school", "franco-flemish-school"),
            ("groups-ref-roman-school", "roman-school"),
            ("groups-ref-venetian-school", "venetian-school"),
            ("groups-ref-neapolitan-opera-school", "neapolitan-opera-school"),
            ("groups-ref-mannheim-school", "mannheim-school"),
            ("groups-ref-new-german-school", "new-german-school"),
            ("balakirev-circle", None),
            ("societe-nationale-de-musique", None),
            ("groups-ref-franck-school-french-revival", "franck-school-french-revival"),
            ("groups-ref-giovane-scuola", "giovane-scuola"),
            ("groups-ref-young-poland-music", "young-poland-music"),
            ("groups-ref-second-viennese-school", "second-viennese-school"),
            ("groups-ref-generazione-dell-ottanta", "generazione-dell-ottanta"),
            ("groups-ref-les-six", "les-six"),
            ("la-jeune-france", None),
            ("groups-ref-darmstadt-traditions", "darmstadt-traditions"),
        ])
        self.assertEqual([row["sort_order"] for row in children], list(range(1, 18)))
        labels = {
            "groups-ref-franco-flemish-school": "后世史学归纳",
            "groups-ref-new-german-school": "同时代评论与美学阵营",
            "groups-ref-second-viennese-school": "师承网络与后世称谓",
            "balakirev-circle": "非正式作曲家圈子",
            "societe-nationale-de-musique": "正式音乐协会",
            "la-jeune-france": "有组织的作曲家团体",
        }
        index = {row["id"]: row for row in rows}
        category_ids = validate_category_rows(rows)
        parents = {row.get("parent_id") for row in rows}
        self.assertEqual(index[parent_id]["parent_id"], "styles")
        self.assertTrue(index[parent_id]["sources"])
        for row in children:
            self.assertNotIn(row["id"], parents)
            self.assertTrue(row["sources"])
            self.assertTrue(row["description"].partition("。")[2])
            if row["id"] in labels:
                self.assertEqual(row["description"].partition("。")[0], labels[row["id"]])
            if "target_id" in row:
                self.assertNotIn(row["id"], category_ids)
                target = index[row["target_id"]]
                self.assertEqual(index[target["parent_id"]]["parent_id"], "history")
            else:
                self.assertIn(row["id"], category_ids)
                self.assertEqual(row["status"], "planned")

    def test_compositional_styles_reuse_history_and_distinguish_techniques(self):
        rows = read_json(DEFAULT_CATEGORIES)["categories"]
        parent_id = "compositional-styles"
        children = sorted(
            (row for row in rows if row.get("parent_id") == parent_id),
            key=lambda row: row["sort_order"],
        )
        self.assertEqual([row["target_id"] for row in children], [
            "galant-style",
            "empfindsamer-stil",
            "sturm-und-drang",
            "program-music-symphonic-poem",
            "musical-impressionism",
            "early-expressionism",
            "free-atonality",
            "central-eastern-european-folk-modernism",
            "twelve-tone-music",
            "neoclassicism",
            "postwar-serialism",
            "aleatoric-indeterminacy",
            "polish-sonorism",
            "american-minimalism",
            "polystylism-collage",
            "spectral-music",
            "postminimalism",
            "new-tonality",
            "new-simplicity",
            "new-complexity",
        ])
        self.assertEqual([row["sort_order"] for row in children], list(range(1, 21)))
        kinds = {
            "galant-style": "作曲风格",
            "program-music-symphonic-poem": "创作倾向与体裁",
            "free-atonality": "创作倾向（音高组织）",
            "twelve-tone-music": "具体作曲技法",
            "postwar-serialism": "技法实践与创作倾向",
            "aleatoric-indeterminacy": "作曲与演奏方法",
            "new-tonality": "创作倾向",
        }
        index = {row["id"]: row for row in rows}
        category_ids = validate_category_rows(rows)
        self.assertEqual(index[parent_id]["parent_id"], "styles")
        self.assertTrue(index[parent_id]["sources"])
        for row in children:
            self.assertEqual(row["id"], f"compositional-ref-{row['target_id']}")
            self.assertNotIn(row["id"], category_ids)
            self.assertTrue(row["sources"])
            target = index[row["target_id"]]
            self.assertEqual(index[target["parent_id"]]["parent_id"], "history")
            if row["target_id"] in kinds:
                self.assertEqual(row["description"].partition("。")[0], kinds[row["target_id"]])

    def test_genre_specific_styles_reuse_history_and_describe_repertoire_scope(self):
        rows = read_json(DEFAULT_CATEGORIES)["categories"]
        parent_id = "genre-specific-styles"
        children = sorted(
            (row for row in rows if row.get("parent_id") == parent_id),
            key=lambda row: row["sort_order"],
        )
        self.assertEqual([row["target_id"] for row in children], [
            "italian-madrigal-tradition",
            "french-chanson-tradition",
            "german-lied",
            "french-melodie",
            "french-baroque-sacred",
            "romantic-sacred-choral",
            "venetian-opera",
            "french-baroque-court-opera",
            "classical-opera-seria",
            "classical-opera-buffa",
            "classical-opera-comique",
            "classical-singspiel",
            "italian-bel-canto-opera",
            "french-grand-opera",
            "operatic-verismo",
            "contemporary-opera-music-theatre",
            "romantic-ballet",
            "italian-baroque-instrumental",
            "romantic-piano-music",
            "franck-school-french-revival",
            "program-music-symphonic-poem",
            "fin-de-siecle-symphonic",
        ])
        self.assertEqual([row["sort_order"] for row in children], list(range(1, 23)))
        index = {row["id"]: row for row in rows}
        category_ids = validate_category_rows(rows)
        self.assertEqual(index[parent_id]["parent_id"], "styles")
        self.assertTrue(index[parent_id]["sources"])
        for row in children:
            self.assertEqual(row["id"], f"genre-style-ref-{row['target_id']}")
            self.assertNotIn(row["id"], category_ids)
            self.assertTrue(row["description"])
            self.assertTrue(row["sources"])
            target = index[row["target_id"]]
            self.assertEqual(index[target["parent_id"]]["parent_id"], "history")
        self.assertIn("严肃题材", index["genre-style-ref-classical-opera-comique"]["description"])
        self.assertIn("体裁", index["genre-style-ref-program-music-symphonic-poem"]["description"])
        self.assertIn("聚焦性格小品", index["genre-style-ref-romantic-piano-music"]["description"])

    def test_historical_styles_reference_style_traditions_with_sources(self):
        rows = read_json(DEFAULT_CATEGORIES)["categories"]
        index = {row["id"]: row for row in rows}
        parent_id = "historical-styles"
        children = sorted(
            (row for row in rows if row.get("parent_id") == parent_id),
            key=lambda row: row["sort_order"],
        )
        self.assertEqual([row["target_id"] for row in children], [
            "ars-antiqua",
            "ars-nova",
            "ars-subtilior",
            "franco-flemish-school",
            "venetian-school",
            "early-italian-baroque",
            "french-baroque-instrumental",
            "galant-style",
            "empfindsamer-stil",
            "viennese-classicism",
            "german-romantic-opera",
            "brahms-classical-tradition",
            "post-wagnerianism",
            "musical-impressionism",
            "early-expressionism",
            "neoclassicism",
            "central-eastern-european-folk-modernism",
            "early-20th-century-tonal-traditions",
            "polish-sonorism",
            "american-minimalism",
            "polystylism-collage",
            "spectral-music",
        ])
        self.assertEqual([row["sort_order"] for row in children], list(range(1, 23)))
        category_ids = validate_category_rows(rows)
        self.assertEqual(index[parent_id]["parent_id"], "styles")
        self.assertIn("历史时期主要按年代组织材料", index[parent_id]["directory_note"])
        self.assertTrue(index[parent_id]["sources"])
        for row in children:
            self.assertEqual(row["id"], f"historical-ref-{row['target_id']}")
            self.assertNotIn(row["id"], category_ids)
            self.assertTrue(row["description"])
            self.assertTrue(row["sources"])
            target = index[row["target_id"]]
            self.assertEqual(index[target["parent_id"]]["parent_id"], "history")
            for key in ("name_zh", "name_en", "status", "start_year", "end_year"):
                self.assertNotIn(key, row)

    def test_pitch_harmony_distinguishes_theory_methods_and_historical_references(self):
        rows = read_json(DEFAULT_CATEGORIES)["categories"]
        index = {row["id"]: row for row in rows}
        parent_id = "pitch-harmony"
        children = sorted(
            (row for row in rows if row.get("parent_id") == parent_id),
            key=lambda row: row["sort_order"],
        )
        expected = [
            ("tuning-temperament", "音高体系"),
            ("pitch-classes-intervals", "音高材料"),
            ("scales-modes", "音高体系"),
            ("major-minor-tonality", "音高体系"),
            ("symmetrical-pitch-collections", "音高材料"),
            ("microtonal-pitch-systems", "音高体系"),
            ("pitch-class-set-analysis", "音高分析工具"),
            ("pitch-harmony-ref-free-atonality", "历史参照"),
            ("chord-structure-voicing", "和声概念"),
            ("consonance-dissonance-resolution", "和声概念"),
            ("harmonic-function", "和声概念"),
            ("harmonic-cadences", "和声概念"),
            ("chromatic-harmony", "和声概念"),
            ("tonicization-modulation", "作曲技法"),
            ("modal-mixture-borrowing", "作曲技法"),
            ("harmonic-sequences", "作曲技法"),
            ("pedal-points", "作曲技法"),
            ("twelve-tone-technique", "作曲技法"),
            ("pitch-harmony-ref-postwar-serialism", "历史参照"),
            ("pitch-harmony-ref-spectral-music", "历史参照"),
        ]
        targets = {
            "pitch-harmony-ref-free-atonality": "free-atonality",
            "pitch-harmony-ref-postwar-serialism": "postwar-serialism",
            "pitch-harmony-ref-spectral-music": "spectral-music",
        }
        self.assertEqual(index[parent_id]["parent_id"], "techniques")
        self.assertTrue(index[parent_id]["sources"])
        self.assertEqual([(row["id"], row["description"].partition("。")[0]) for row in children], expected)
        self.assertEqual([row["sort_order"] for row in children], list(range(1, len(expected) + 1)))
        self.assertEqual({row["id"]: row["target_id"] for row in children if "target_id" in row}, targets)
        self.assertFalse(any(row.get("parent_id") in {node["id"] for node in children} for row in rows))
        category_ids = validate_category_rows(rows)
        for row in children:
            self.assertTrue(row["sources"])
            if row["id"] in targets:
                target = index[targets[row["id"]]]
                self.assertEqual(index[target["parent_id"]]["parent_id"], "history")
            else:
                self.assertIn(row["id"], category_ids)
                self.assertEqual(row["status"], "planned")
                self.assertTrue(row["name_zh"] and row["name_en"])

    def test_melody_syntax_groups_material_phrase_structure_and_development(self):
        rows = read_json(DEFAULT_CATEGORIES)["categories"]
        index = {row["id"]: row for row in rows}
        parent_id = "melody-syntax"
        children = sorted(
            (row for row in rows if row.get("parent_id") == parent_id),
            key=lambda row: row["sort_order"],
        )
        by_focus = {
            "旋律材料": [
                "melodic-contour", "melody-syntax-ref-pitch-classes-intervals",
                "melodic-range-tessitura", "melodic-motive-figure", "melodic-passing-neighbor-tones",
            ],
            "乐句结构": [
                "phrase-boundaries-grouping", "melody-syntax-ref-harmonic-cadences", "phrase-rhythm",
                "sentence-theme-type", "period-theme-type", "hybrid-theme-types", "phrase-expansion-elision",
                "melody-syntax-ref-german-lied",
            ],
            "旋律发展技法": [
                "melodic-repetition-variation", "melodic-fragmentation",
                "melody-syntax-ref-harmonic-sequences", "melodic-inversion-retrograde",
                "melodic-augmentation-diminution", "melody-syntax-ref-brahms-classical-tradition",
            ],
        }
        expected = [(node_id, focus) for focus, node_ids in by_focus.items() for node_id in node_ids]
        targets = {
            "melody-syntax-ref-pitch-classes-intervals": "pitch-classes-intervals",
            "melody-syntax-ref-harmonic-cadences": "harmonic-cadences",
            "melody-syntax-ref-german-lied": "german-lied",
            "melody-syntax-ref-harmonic-sequences": "harmonic-sequences",
            "melody-syntax-ref-brahms-classical-tradition": "brahms-classical-tradition",
        }
        self.assertEqual(index[parent_id]["parent_id"], "techniques")
        self.assertTrue(index[parent_id]["sources"])
        self.assertEqual([(row["id"], row["description"].partition("。")[0]) for row in children], expected)
        self.assertEqual([row["sort_order"] for row in children], list(range(1, len(expected) + 1)))
        self.assertEqual({row["id"]: row["target_id"] for row in children if "target_id" in row}, targets)
        child_ids = {row["id"] for row in children}
        self.assertFalse(any(row.get("parent_id") in child_ids for row in rows))
        category_ids = validate_category_rows(rows)
        for row in children:
            with self.subTest(category_id=row["id"]):
                self.assertTrue(row["sources"])
                if row["id"] in targets:
                    self.assertNotIn(row["id"], category_ids)
                    self.assertIn(row["target_id"], category_ids)
                else:
                    self.assertEqual(row["status"], "planned")
                    self.assertTrue(row["name_zh"] and row["name_en"])

    def test_expanded_branches_have_flat_sourced_directories(self):
        rows = read_json(DEFAULT_CATEGORIES)["categories"]
        known_categories = validate_category_rows(rows)
        index = {row["id"]: row for row in rows}
        expected = {
            "rhythm-time": ("techniques", 14, 3),
            "form-motivic-development": ("techniques", 15, 5),
            "texture-counterpoint": ("techniques", 14, 4),
            "orchestration-timbre": ("techniques", 12, 5),
            "vocal-writing": ("techniques", 14, 6),
            "solo-ensemble-vocal": ("genres", 8, 4),
            "opera-music-theatre": ("genres", 10, 8),
            "choral-music": ("genres", 7, 3),
            "sacred-liturgical-music": ("genres", 9, 2),
            "orchestral-music": ("genres", 7, 4),
            "chamber-music": ("genres", 8, 1),
            "solo-instrumental": ("genres", 8, 2),
            "electronic-experimental-genres": ("genres", 9, 5),
            "philosophy-aesthetic-theory": ("aesthetics", 6, 1),
            "emotional-expression": ("aesthetics", 6, 1),
            "literature-arts": ("aesthetics", 6, 4),
            "religion-spirituality": ("aesthetics", 6, 4),
            "cultural-identity": ("aesthetics", 6, 3),
            "form-meaning": ("aesthetics", 6, 2),
            "dramatic-aesthetics": ("aesthetics", 6, 2),
            "social-thought": ("aesthetics", 6, 2),
            "guided-listening": ("studies", 5, 1),
            "comparative-stylistic-studies": ("studies", 5, 2),
            "comparative-composer-studies": ("studies", 5, 1),
            "evolution-musical-language": ("studies", 5, 4),
            "musical-influence-reception": ("studies", 5, 1),
            "historical-performance-practice": ("studies", 6, 3),
            "vocal-operatic-interpretation": ("studies", 5, 3),
            "bibliographic-musicological-studies": ("studies", 5, 0),
            "composers-by-period": ("composers", 8, 8),
            "composers-by-region": ("composers", 14, 14),
            "composers-by-style": ("composers", 6, 6),
            "composers-by-field": ("composers", 8, 8),
            "works-by-genre": ("works", 8, 8),
            "works-by-period": ("works", 8, 8),
            "works-by-style": ("works", 6, 6),
            "works-by-technique": ("works", 7, 7),
        }
        parent_ids = {row.get("parent_id") for row in rows}
        for parent_id, (section_id, total, reference_total) in expected.items():
            with self.subTest(parent_id=parent_id):
                parent = index[parent_id]
                self.assertEqual(parent["parent_id"], section_id)
                self.assertTrue(parent["directory_note"] and parent["sources"])
                nodes = sorted(
                    (row for row in rows if row.get("parent_id") == parent_id),
                    key=lambda row: row["sort_order"],
                )
                self.assertEqual([node["sort_order"] for node in nodes], list(range(1, total + 1)))
                self.assertEqual(sum("target_id" in node for node in nodes), reference_total)
                for node in nodes:
                    self.assertNotIn(node["id"], parent_ids)
                    self.assertTrue(node["sources"] and node["description"].partition("。")[2])
                    if "target_id" in node:
                        self.assertIn(node["target_id"], known_categories)
                        self.assertNotIn(node["id"], known_categories)
                    else:
                        self.assertEqual(node["status"], "planned")
                        self.assertTrue(node["name_zh"] and node["name_en"])

    def test_entity_classification_axes_reference_existing_directories_in_order(self):
        rows = read_json(DEFAULT_CATEGORIES)["categories"]
        axes = {
            "composers-by-period": "history",
            "composers-by-region": "national-regional-traditions",
            "composers-by-style": "styles",
            "composers-by-field": "genres",
            "works-by-genre": "genres",
            "works-by-period": "history",
            "works-by-style": "styles",
            "works-by-technique": "techniques",
        }

        def children(parent_id):
            return sorted(
                (row for row in rows if row.get("parent_id") == parent_id),
                key=lambda row: row["sort_order"],
            )

        for axis, source in axes.items():
            with self.subTest(axis=axis):
                originals = [row.get("target_id", row["id"]) for row in children(source)]
                references = children(axis)
                self.assertEqual([row["target_id"] for row in references], originals)
                for row in references:
                    self.assertNotIn("name_zh", row)
                    self.assertNotIn("name_en", row)
        for parent_id in ("composer-index", "work-index", "works-by-composer"):
            self.assertFalse(children(parent_id))

    def test_category_source_validation(self):
        source = {"citation": "Test Author. Test publication.", "url": "https://example.org/source"}
        category = {"id": "history", "sources": [source]}
        self.assertEqual(validate_category_rows([category]), {"history"})
        cases = [
            [],
            [{"citation": "", "url": source["url"]}],
            [{"citation": source["citation"]}],
            [{**source, "url": "javascript:alert(1)"}],
            [{**source, "url": "http://example.org"}],
            [{**source, "url": "https://user:password@example.org"}],
            [{**source, "url": "https:///source"}],
        ]
        for invalid in cases:
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "分类依据"):
                validate_category_rows([{**category, "sources": invalid}])

    def test_category_reference_validation(self):
        roots = [{"id": "history"}, {"id": "styles"}, {"id": "topics"}]
        ref = {"id": "reference", "parent_id": "styles", "target_id": "history", "sort_order": 1}
        elsewhere = {**ref, "id": "other-entry", "parent_id": "topics"}
        self.assertEqual(validate_category_rows([*roots, ref, elsewhere]), {"history", "styles", "topics"})
        cases = [
            ([ref, ref], "重复 ID"),
            ([{**ref, "target_id": "missing"}], "指向实际分类"),
            ([{**ref, "target_id": ref["id"]}], "指向实际分类"),
            ([ref, {**elsewhere, "target_id": ref["id"]}], "指向实际分类"),
            ([ref, {**elsewhere, "parent_id": ref["parent_id"]}], "重复引用"),
            ([ref, {**elsewhere, "parent_id": "history", "target_id": "styles"}], "循环"),
            ([ref, {"id": "leaf", "parent_id": ref["id"]}], "父级"),
            ([{**ref, "status": "published"}], "导航字段"),
        ]
        for invalid, message in cases:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                validate_category_rows([*roots, *invalid])


if __name__ == "__main__":
    unittest.main()
