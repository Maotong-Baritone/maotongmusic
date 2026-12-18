import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import build_pages


ROOT = Path(__file__).resolve().parents[1]


def test_pages_build_contains_only_public_assets():
    # Existing publication tools also call this entry point to generate dist/.
    subprocess.run([sys.executable, str(ROOT / "tools" / "build_pages.py")], cwd=ROOT, check=True)
    check_public_assets(ROOT / "dist")


class PagesBuildTest(unittest.TestCase):
    def test_repertoire_assets_and_navigation(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "dist"
            with patch.object(build_pages, "OUTPUT", output):
                build_pages.build()
            check_public_assets(output)
            repertoire = output / "repertoire"
            public = {"index.html", "repertoire.css", "repertoire.js", "repertoire-core.js",
                      "data/composers.json", "data/works.json", "data/versions.json", "data/tags.json"}
            self.assertEqual({p.relative_to(repertoire).as_posix() for p in repertoire.rglob("*") if p.is_file()}, public)
            for name in public:
                self.assertEqual((repertoire / name).read_bytes(), (ROOT / "repertoire" / name).read_bytes())
            for name in ("index.html", "literature.html", "resources.html", "contact.html", "encyclopedia/index.html"):
                nav = (output / name).read_text(encoding="utf-8").split("</nav>", 1)[0]
                prefix = "../" if name.startswith("encyclopedia/") else ""
                self.assertIn(f'href="{prefix}repertoire/index.html">声乐曲目库</a>', nav)


def check_public_assets(output):
    svg = output / "img/favicon.svg"
    ico = output / "img/favicon.ico"
    assert svg.read_text(encoding="utf-8").startswith("<svg ")
    data = ico.read_bytes()
    assert struct.unpack_from("<HHH", data) == (0, 1, 4)
    for index, size in enumerate((16, 32, 48, 64)):
        width, height, length, offset = struct.unpack_from("<BB6xII", data, 6 + index * 16)
        assert width == height == size and offset + length <= len(data)
        assert data[offset:offset + 8] == b"\x89PNG\r\n\x1a\n"
    for page in output.rglob("*.html"):
        head = page.read_text(encoding="utf-8").partition("</head>")[0]
        prefix = "../" * (len(page.relative_to(output).parts) - 1)
        for icon in (ico, svg):
            assert any('rel="icon"' in line and f'href="{prefix}img/{icon.name}"' in line
                       for line in head.splitlines()), (page, icon)

    for relative_path in (
        "index.html",
        "contact.html",
        "resources.html",
        "literature.html",
        "literature.json",
        "js/literature.js",
        "js/catalog-source.js",
        "css/literature.css",
        "data.json",
        "logs.json",
        "site-config.json",
        "css/style.css",
        "js/app.js",
    ):
        assert (output / relative_path).is_file()

    for private_path in ("scores", "imports", "backup", "templates", "tools"):
        assert not (output / private_path).exists()

    assert all(
        path.stat().st_size <= 25 * 1024 * 1024
        for path in output.rglob("*")
        if path.is_file()
    )
