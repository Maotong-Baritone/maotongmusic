"""Read-only verification of the bounded homepage entry publication."""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
API = 'https://api.github.com/repos/Maotong-Baritone/maotongmusic/'
SITE = 'https://maotong.me/maotongmusic/'


def main():
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    credential = subprocess.run(['git', 'credential', 'fill'], input='protocol=https\nhost=github.com\n\n',
                                text=True, capture_output=True, check=True, timeout=40)
    values = dict(line.split('=', 1) for line in credential.stdout.splitlines() if '=' in line)
    auth = values['password']
    request = Request(API + f'actions/runs?head_sha={revision}&per_page=10', headers={
        'Authorization': 'Bearer ' + auth, 'Accept': 'application/vnd.github+json', 'User-Agent': 'MaotongMusic-UploadVerification/1'})
    with urlopen(request, timeout=30) as response:
        runs = json.load(response)['workflow_runs']
    selected = [row for row in runs if row['path'] == '.github/workflows/deploy-pages.yml']
    request = Request(SITE + '?submission-entry=' + revision[:12], headers={
        'Cache-Control': 'no-cache', 'User-Agent': 'MaotongMusic-UploadVerification/1'})
    with urlopen(request, timeout=30) as response:
        content = response.read()
    # Compare the published Git blob; Windows working-tree CRLF differs from Pages' LF bytes.
    expected = subprocess.check_output(['git', 'show', f'{revision}:dist/index.html'], cwd=ROOT)
    receipt = {'commit': revision, 'website': SITE, 'upload_url': 'https://upload.maotong.me/',
               'live_homepage_matches_dist': content == expected,
               'entry_present': b'href="https://upload.maotong.me/"' in content,
               'homepage_sha256': hashlib.sha256(content).hexdigest(),
               'runs': [{'status': row['status'], 'conclusion': row['conclusion'], 'url': row['html_url']} for row in selected]}
    output = ROOT / 'output/user_submissions'
    output.mkdir(parents=True, exist_ok=True)
    (output / 'homepage_deployment.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(receipt))


if __name__ == '__main__':
    main()
