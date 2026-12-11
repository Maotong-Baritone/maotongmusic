"""Commit, deploy, and verify one already uploaded full-score batch."""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'output/local_sheetmusic/2026-10-29/full_scores'
API = 'https://api.github.com/repos/Maotong-Baritone/maotongmusic/'
SITE = 'https://maotong.me/maotongmusic/'


def git(*args, binary=False):
    p = subprocess.run(['git', '-c', 'core.excludesFile=' + str(ROOT / '.gitignore'), *args],
                       cwd=ROOT, capture_output=True, timeout=180)
    if p.returncode:
        raise RuntimeError(p.stderr.decode('utf-8', errors='replace')[:1200])
    return p.stdout if binary else p.stdout.decode('utf-8').strip()


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def token():
    p = subprocess.run(['git', 'credential', 'fill'], input='protocol=https\nhost=github.com\n\n',
                       text=True, capture_output=True, timeout=40)
    if p.returncode:
        raise RuntimeError('GitHub credential helper unavailable')
    result = dict(line.split('=', 1) for line in p.stdout.splitlines() if '=' in line).get('password')
    if not result:
        raise RuntimeError('No GitHub credential returned')
    return result


def deploy(stage, receipt):
    assert receipt['public_pdf_verified_count'] == receipt['authorized_count']
    assert receipt['local_catalog_count'] == receipt['authorized_count']
    assert (ROOT / 'dist').resolve() == Path('C:/Users/yumao/Desktop/maotongmusic/dist')
    for command in [['validate_library.py', '--strict'], ['tools/build_pages.py']]:
        subprocess.run([sys.executable, '-X', 'utf8', *command], cwd=ROOT, check=True)
    if not receipt.get('deployment_commit'):
        assert git('branch', '--show-current') == 'main'
        assert not git('diff', '--cached', '--name-only'), 'Preserve pre-existing staged work'
        filenames = ['scores/' + r['filename'] for r in receipt['files']]
        paths = filenames + ['data.json', 'logs.json', 'storage-manifest.json', 'dist/data.json', 'dist/logs.json']
        git('add', '--', *paths)
        staged = git('-c', 'core.quotePath=false', 'diff', '--cached', '--name-only').splitlines()
        assert set(staged) == set(paths), 'Unexpected staged files'
        for row, name in zip(receipt['files'], filenames):
            assert hashlib.sha256(git('show', ':' + name, binary=True)).hexdigest() == row['sha256'], 'Git altered PDF bytes'
        git('diff', '--cached', '--check', '--', *paths[-5:])
        git('commit', '-m', f'Add {receipt["authorized_count"]} reviewed local full scores ({receipt["batch_id"]})')
        receipt['deployment_commit'] = git('rev-parse', 'HEAD')
        receipt['website_status'] = 'committed_waiting_for_push'
        dump(stage / 'publication.json', receipt)
    git('push', 'origin', 'main')
    receipt['website_status'] = 'awaiting_deployment'
    dump(stage / 'publication.json', receipt)
    print(json.dumps({'pushed': receipt['deployment_commit'], 'batch_id': receipt['batch_id']}, ensure_ascii=False), flush=True)


def verify(stage, receipt):
    commit = receipt['deployment_commit']
    credential = token()
    def api(path):
        request = Request(API + path, headers={'Authorization': 'Bearer ' + credential,
                          'User-Agent': 'MaoTongMusic-FullScorePublication', 'Accept': 'application/vnd.github+json',
                          'X-GitHub-Api-Version': '2022-11-28'})
        with urlopen(request, timeout=30) as response:
            return json.load(response)
    previous = None
    deadline = time.monotonic() + 600
    while time.monotonic() < deadline:
        runs = api(f'actions/runs?head_sha={commit}&per_page=10')['workflow_runs']
        runs = [r for r in runs if r['path'] == '.github/workflows/deploy-pages.yml']
        state = [(r['id'], r['status'], r['conclusion']) for r in runs]
        if state != previous:
            print(json.dumps({'workflow': state}, ensure_ascii=False), flush=True)
            previous = state
        if runs and runs[0]['status'] == 'completed':
            if runs[0]['conclusion'] != 'success':
                raise RuntimeError('Deployment failed: ' + runs[0]['html_url'])
            break
        time.sleep(10)
    else:
        raise RuntimeError('Deployment has not completed; safe to resume verification')
    run = runs[0]
    deployments = api(f'deployments?sha={commit}&per_page=10')
    confirmed = []
    for d in deployments:
        if d['environment'] == 'github-pages':
            statuses = api(f'deployments/{d["id"]}/statuses')
            if statuses and statuses[0]['state'] == 'success':
                confirmed.append(d['id'])
    assert confirmed, 'No successful deployment for intended commit'
    artifacts = api(f'actions/runs/{run["id"]}/artifacts')['artifacts']
    artifact = next(a for a in artifacts if a['name'] == 'github-pages')
    assert artifact['size_in_bytes'] < 25 * 1024**2
    pages = api('pages')
    assert pages['build_type'] == 'workflow' and pages['html_url'] == SITE
    def fetch(name):
        with urlopen(Request(SITE + name + '?commit=' + commit[:12], headers={'Cache-Control': 'no-cache',
                              'User-Agent': 'MaoTongMusic-FullScorePublication'}), timeout=35) as response:
            return name, json.load(response)
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        online = dict(pool.map(fetch, ['data.json', 'logs.json', 'site-config.json']))
    assert all(online[name] == json.loads((ROOT / name).read_text(encoding='utf-8')) for name in online)
    assert sum(r.get('import_batch_id') == receipt['batch_id'] for r in online['data.json']) == receipt['authorized_count']
    receipt.update(website_status='verified_live', website_published_count=receipt['authorized_count'],
                   website_verified_at=datetime.now(timezone.utc).isoformat(),
                   deployment_verification={'commit': commit, 'workflow_run': run['id'], 'workflow_url': run['html_url'],
                     'deployment_ids': confirmed, 'artifact_bytes': artifact['size_in_bytes'],
                     'catalog_count': len(online['data.json']), 'catalog_matches': True,
                     'homepage_logs_match': True, 'r2_configuration_matches': True})
    dump(stage / 'publication.json', receipt)
    print(json.dumps({'website_status': 'verified_live', 'batch_id': receipt['batch_id'],
                      'published_count': receipt['authorized_count'], 'catalog_count': len(online['data.json']),
                      'artifact_bytes': artifact['size_in_bytes']}, ensure_ascii=False), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--batch', type=int, choices=range(1, 7), required=True)
    parser.add_argument('--verify-only', action='store_true')
    args = parser.parse_args()
    stage = BASE / 'batches' / f'{args.batch:02d}'
    receipt = json.loads((stage / 'publication.json').read_text(encoding='utf-8'))
    if not args.verify_only:
        deploy(stage, receipt)
    verify(stage, receipt)


if __name__ == '__main__':
    main()
