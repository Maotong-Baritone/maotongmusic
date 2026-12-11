"""Deploy the two appended lyric references and verify all public assets."""
import argparse
import concurrent.futures
import hashlib
import json
import subprocess
import sys
import time
from datetime import datetime,timezone
from urllib.request import Request,urlopen
import deploy_local_full_scores as common

ROOT=common.ROOT
OUT=ROOT/'output/local_sheetmusic/2026-10-29/foreign_vocal_books/literature'

def read(path):return json.loads(path.read_text(encoding='utf-8'))
def save(receipt):common.dump(OUT/'publication.json',receipt)


def main():
    p=argparse.ArgumentParser();p.add_argument('--verify-only',action='store_true');args=p.parse_args()
    receipt=read(OUT/'publication.json');assert receipt['public_pdf_verified_count']==2
    catalog=read(ROOT/'literature.json');assert len(catalog['documents'])==5
    assert catalog['documents'][:2]==receipt['files'] and catalog['documents'][2:]==read(OUT/'baseline_literature.json')['documents']
    if not args.verify_only:
        assert (ROOT/'dist').resolve()==ROOT.resolve()/'dist'
        for command in [['validate_library.py','--strict'],['tools/validate_literature.py'],['tools/build_pages.py']]:
            subprocess.run([sys.executable,'-X','utf8',*command],cwd=ROOT,check=True)
        covers=[d['cover'] for d in receipt['files']]
        front=['literature.json','logs.json',*covers];paths=front+['dist/'+v for v in front]+['tests/test_composer_navigation.py']
        if not receipt.get('deployment_commit'):
            assert common.git('branch','--show-current')=='main'
            staged=set(common.git('-c','core.quotePath=false','diff','--cached','--name-only').splitlines())
            assert not staged or staged==set(paths)
            assert not common.git('diff','--name-only','--','data.json','storage-manifest.json','site-config.json')
            old_logs=read(ROOT/receipt['backup_directory']/'logs.json');logs=read(ROOT/'logs.json')
            assert logs[1:]==old_logs and logs[0]['batch_id']==receipt['batch_id']
            common.git('add','--',*paths)
            assert set(common.git('-c','core.quotePath=false','diff','--cached','--name-only').splitlines())==set(paths)
            assert not any(v.endswith('.pdf') for v in paths)
            for cover in covers:assert common.git('show',':'+cover,binary=True)==(ROOT/cover).read_bytes()
            common.git('diff','--cached','--check')
            common.git('commit','-m','Add German and French word-for-word lyric references')
            receipt.update(deployment_commit=common.git('rev-parse','HEAD'),website_status='committed_waiting_for_push');save(receipt)
        common.git('push','origin','main')
        receipt['website_status']='awaiting_deployment';save(receipt)
        print(json.dumps(dict(pushed=receipt['deployment_commit'])),flush=True)
    credential=common.token()
    def api(path):
        with urlopen(Request(common.API+path,headers={'Authorization':'Bearer '+credential,'User-Agent':'MaoTongMusic-LyricReferencePublication',
             'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'}),timeout=30) as response:return json.load(response)
    deadline=time.monotonic()+600;previous=None
    while time.monotonic()<deadline:
        runs=[r for r in api('actions/runs?head_sha='+receipt['deployment_commit']+'&per_page=10')['workflow_runs'] if r['path']=='.github/workflows/deploy-pages.yml']
        state=[(r['id'],r['status'],r['conclusion']) for r in runs]
        if state!=previous:print(json.dumps(dict(workflow=state)),flush=True);previous=state
        if runs and runs[0]['status']=='completed':
            assert runs[0]['conclusion']=='success','Deployment failed';break
        time.sleep(10)
    else:raise RuntimeError('Deployment pending; resume verification from saved receipt')
    run=runs[0];deployments=api('deployments?sha='+receipt['deployment_commit']+'&per_page=10')
    confirmed=[d['id'] for d in deployments if d['environment']=='github-pages' and api(f'deployments/{d["id"]}/statuses')[0]['state']=='success']
    assert confirmed
    public_paths=sorted(p.relative_to(ROOT/'dist').as_posix() for p in (ROOT/'dist').rglob('*') if p.is_file())
    assert len(public_paths)==22 and not any(p.endswith('.pdf') for p in public_paths)
    def verify_file(name):
        expected=common.git('show',receipt['deployment_commit']+':dist/'+name,binary=True)
        with urlopen(Request(common.SITE+name+'?commit='+receipt['deployment_commit'][:12],headers={'Cache-Control':'no-cache',
                     'User-Agent':'MaoTongMusic-LyricReferenceVerification/1.0'}),timeout=40) as response:content=response.read()
        assert content==expected,'Public asset mismatch: '+name
        return dict(path=name,sha256=hashlib.sha256(content).hexdigest(),bytes=len(content))
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:verified=list(pool.map(verify_file,public_paths))
    artifact=next(a for a in api(f'actions/runs/{run["id"]}/artifacts')['artifacts'] if a['name']=='github-pages')
    assert artifact['size_in_bytes']<25*1024**2
    receipt.update(status='deployed_http_verified',website_status='awaiting_browser_verification',verified_at=datetime.now(timezone.utc).isoformat(),
                   workflow_url=run['html_url'],workflow_run=run['id'],deployment_ids=confirmed,artifact_bytes=artifact['size_in_bytes'],public_files=verified)
    save(receipt);print(json.dumps(dict(status=receipt['status'],public_files_verified=len(verified),artifact_bytes=artifact['size_in_bytes'])),flush=True)


if __name__=='__main__':main()
