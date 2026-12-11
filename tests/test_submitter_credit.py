from __future__ import annotations

import shutil
import subprocess
import unittest

from test_composer_navigation import PRELUDE, ROOT


@unittest.skipUnless(shutil.which('node'), 'Node.js is needed for submitter display checks')
class SubmitterCreditTest(unittest.TestCase):
    def run_js(self, script):
        result = subprocess.run(['node', '-e', PRELUDE + script], cwd=ROOT,
                                capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)

    def test_empty_credit_is_hidden_and_names_are_escaped_without_email(self):
        self.run_js(r'''
assert.equal(context.renderSubmitterCredit({}), '');
assert.equal(context.renderSubmitterCredit({submitter_name:'  '}), '');
assert.equal(context.renderSubmitterCredit({submitter_name:{name:'unexpected'}}), '');
const html=context.renderSubmitterCredit({submitter_name:' <img src=x onerror=alert(1)> ',submitter_email:'private@example.test'});
assert(html.includes('投稿：&lt;img'));
assert(!html.includes('<img'));
assert(!html.includes('private@example.test'));
''')

    def test_recent_desktop_and_mobile_surfaces_show_credit(self):
        self.run_js(r'''
context.fixture=[{id:1,public_id:'ce1b8633-497e-46ec-b18a-a2d62c700da7',title:'A song',composer:'A composer',category:'艺术歌曲',filename:'fixture.pdf',date:'2026-11-04',submitter_name:'投稿测试名',submitter_email:'private@example.test'}];
evaluate('musicData=fixture;initComposerDirectory(musicData)');
context.renderRecent();context.renderPaginationTable(context.fixture);
for(const id of ['recentList','mainTableBody','mobileScoreList']) {
 assert(element(id).innerHTML.includes('投稿：投稿测试名'),id);
 assert(!element(id).innerHTML.includes('private@example.test'),id);
}
''')

    def test_switching_detail_clears_the_previous_submitter(self):
        self.run_js(r'''
context.navigator={userAgent:''};
context.document.baseURI='https://example.test/library/';
context.bootstrap.Modal.getOrCreateInstance=()=>({show(){}});
context.clearPdfPreview=()=>{};
context.fixture=[
 {id:1,title:'Credited song',composer:'A composer',category:'艺术歌曲',filename:'one.pdf',submitter_name:' <b>昵称</b> '},
 {id:2,title:'Uncredited song',composer:'A composer',category:'艺术歌曲',filename:'two.pdf'}
];
evaluate('musicData=fixture;initComposerDirectory(musicData)');
context.openDetail('1');
assert.equal(element('mSubmitterRow').hidden,false);
assert.equal(element('mSubmitter').textContent,'<b>昵称</b>');
assert.equal(element('mSubmitter').innerHTML,'');
context.openDetail('2');
assert.equal(element('mSubmitterRow').hidden,true);
assert.equal(element('mSubmitter').textContent,'');
''')


if __name__ == '__main__':
    unittest.main()
