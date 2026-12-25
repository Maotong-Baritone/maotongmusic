"""Older phones must be able to run the public scripts: one unknown token stops a whole file and every count stays empty."""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = sorted(path for folder in ('js', 'repertoire', 'encyclopedia') for path in (ROOT / folder).glob('*.js'))
PARSE = """
const {parse} = require('internal/deps/acorn/acorn/dist/acorn'), fs = require('fs'), bad = [];
for (const file of JSON.parse(process.argv[1])) {
  try { parse(fs.readFileSync(file, 'utf8'), {ecmaVersion: 2020}); } catch (error) { bad.push(file + ': ' + error.message); }
}
console.log(JSON.stringify(bad));
"""


class BrowserSupportTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'), 'Node.js required')
    def test_public_scripts_use_syntax_older_browsers_understand(self):
        result = subprocess.run(['node', '--expose-internals', '-e', PARSE, json.dumps([str(path) for path in SCRIPTS])],
                                capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), [])

    def test_no_features_missing_from_iphones_before_2023(self):
        for path in SCRIPTS:
            self.assertIsNone(re.search(r'\(\?<[!=]|Object\.hasOwn\(', path.read_text(encoding='utf-8')), path.name)

    def test_home_page_does_not_show_zero_before_scores_arrive(self):
        html = (ROOT / 'index.html').read_text(encoding='utf-8')
        self.assertNotRegex(html, r'count-badge"[^>]*>0<')
        self.assertGreater(html.index("typeof window.openLyricsReader !== 'function'"), html.index('src="js/app.js'))


if __name__ == '__main__':
    unittest.main()
