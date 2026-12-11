"""Record the rollout of the bounded public-only GitHub Pages artifact."""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import io
import json
import subprocess
import tarfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/deployment_dist_only/2026-10-29'
API = 'https://api.github.com/repos/Maotong-Baritone/maotongmusic/'
SITE = 'https://maotong.me/maotongmusic/'


def get_token() -> str:
    p = subprocess.run(['git', 'credential', 'fill'], input='protocol=https\nhost=github.com\n\n',
                       text=True, capture_output=True, timeout=40)
    if p.returncode:
        raise RuntimeError('GitHub credential helper unavailable')
    token = dict(line.split('=', 1) for line in p.stdout.splitlines() if '=' in line).get('password')
    if not token:
        raise RuntimeError('No GitHub credential returned')
    return token


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--finalize', action='store_true')
    args = parser.parse_args()
    receipt = json.loads((OUT / 'publication.json').read_text(encoding='utf-8'))
    commit = receipt['deployment_commit']
    token = get_token()

    def api(path: str):
        request = Request(API + path, headers={'Authorization': 'Bearer ' + token,
                          'User-Agent': 'MaoTongMusic-PagesVerification',
                          'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28'})
        with urlopen(request, timeout=30) as response:
            return json.load(response)

    requests = {'pages': 'pages', 'runs': f'actions/runs?head_sha={commit}&per_page=10',
                'deployments': f'deployments?sha={commit}&per_page=10'}
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        pending = {name: pool.submit(api, path) for name, path in requests.items()}
        data = {name: f.result() for name, f in pending.items()}
    runs = [r for r in data['runs']['workflow_runs'] if r['path'] == '.github/workflows/deploy-pages.yml']
    deployments = []
    for d in data['deployments']:
        if d['environment'] != 'github-pages':
            continue
        states = api(f'deployments/{d["id"]}/statuses')
        deployments.append({'id': d['id'], 'sha': d['sha'],
                            'state': states[0]['state'] if states else None})
    snapshot = {'checked_at': datetime.now(timezone.utc).isoformat(), 'commit': commit,
                'build_type': data['pages']['build_type'], 'website': data['pages']['html_url'],
                'runs': [{k: r[k] for k in ('id', 'name', 'status', 'conclusion', 'html_url')} for r in runs],
                'deployments': deployments, 'artifacts': []}
    if runs:
        run = runs[0]
        jobs = api(f'actions/runs/{run["id"]}/jobs')
        snapshot['jobs'] = [{'name': j['name'], 'status': j['status'], 'conclusion': j['conclusion'],
                              'steps': [{k: s.get(k) for k in ('name', 'status', 'conclusion')}
                                        for s in j['steps']]} for j in jobs['jobs']]
        artifacts = api(f'actions/runs/{run["id"]}/artifacts')['artifacts']
        snapshot['artifacts'] = [{k: a[k] for k in ('id', 'name', 'size_in_bytes', 'expired')} for a in artifacts]
    complete = any(r['conclusion'] == 'success' for r in runs) and any(d['state'] == 'success' for d in deployments)
    if complete:
        selected = next(a for a in artifacts if a['name'] == 'github-pages')
        if selected['size_in_bytes'] > 50 * 1024**2:
            raise RuntimeError('Unexpectedly large public deployment artifact')
        # GitHub redirects the authenticated archive request to a signed download URL.
        # Read the redirect without forwarding credentials to the artifact host.
        from urllib.request import HTTPRedirectHandler, build_opener

        class NoRedirect(HTTPRedirectHandler):
            def redirect_request(self, request, fp, code, message, headers, new_url):
                return None

        archive_request = Request(API + f'actions/artifacts/{selected["id"]}/zip',
                                  headers={'Authorization': 'Bearer ' + token,
                                           'User-Agent': 'MaoTongMusic-PagesVerification'})
        try:
            response = build_opener(NoRedirect()).open(archive_request, timeout=30)
            archive = response.read()
        except HTTPError as exc:
            if exc.code != 302:
                raise
            with urlopen(Request(exc.headers['Location'], headers={'User-Agent': 'MaoTongMusic-PagesVerification'}), timeout=35) as response:
                archive = response.read()
        with zipfile.ZipFile(io.BytesIO(archive)) as zipped:
            names = zipped.namelist()
            if len(names) != 1 or not names[0].endswith('.tar'):
                raise RuntimeError('Unexpected artifact archive layout')
            tar_bytes = zipped.read(names[0])
        with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode='r:*') as tar:
            members = [m for m in tar.getmembers() if m.isfile()]
            artifact_files = {m.name.removeprefix('./'): tar.extractfile(m).read() for m in members}
        source_paths = subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', commit, 'dist'], cwd=ROOT, text=True).splitlines()
        expected = {p.removeprefix('dist/'): subprocess.check_output(['git', 'show', f'{commit}:{p}'], cwd=ROOT)
                    for p in source_paths}
        if artifact_files != expected:
            raise RuntimeError('Public artifact does not exactly match committed dist files')
        snapshot['artifact_verification'] = {'file_count': len(artifact_files),
            'total_unpacked_bytes': sum(len(v) for v in artifact_files.values()),
            'pdf_count': sum(n.lower().endswith('.pdf') for n in artifact_files),
            'matches_committed_dist': True, 'files': sorted(artifact_files)}
        bust = '?deployment=' + commit[:12]

        def fetch_site(name: str):
            with urlopen(Request(SITE + name + bust, headers={'Cache-Control': 'no-cache',
                              'User-Agent': 'MaoTongMusic-PagesVerification'}), timeout=35) as response:
                return name, response.read()

        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
            published = dict(pool.map(fetch_site, expected))
        mismatches = [name for name in expected if expected[name] != published[name]]
        if mismatches:
            raise RuntimeError('Live website does not match artifact: ' + ', '.join(mismatches))
        snapshot['live_assets_verified'] = len(published)
        snapshot['catalog_count'] = len(json.loads(published['data.json']))
        snapshot['homepage_logs_match'] = json.loads(published['logs.json']) == json.loads((ROOT / 'logs.json').read_text(encoding='utf-8'))
        snapshot['r2_configuration_match'] = json.loads(published['site-config.json']) == json.loads((ROOT / 'site-config.json').read_text(encoding='utf-8'))
        if args.finalize:
            receipt.update(status='verified_live', website_verified_at=snapshot['checked_at'], verification=snapshot)
            (OUT / 'publication.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    elif args.finalize:
        raise RuntimeError('Intended deployment has not completed successfully')
    (OUT / 'deployment_check.json').write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(snapshot, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
