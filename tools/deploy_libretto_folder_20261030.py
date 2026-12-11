"""Deploy only the nine reviewed libretto records and covers."""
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
BASE=ROOT/'output/local_sheetmusic/2026-10-30/libretto_folder'


def deploy_literature(stage,r,verify_only):
    assert r['documents']==r['public_pdf_verified_count']==9
    catalog=json.loads((ROOT/'literature.json').read_text(encoding='utf-8'))
    assert len(catalog['documents'])==23 and catalog['documents'][:9]==r['files']
    assert catalog['documents'][9:]==json.loads((BASE/'baseline/literature.json').read_text(encoding='utf-8'))['documents']
    if not verify_only:
        assert (ROOT/'dist').resolve()==ROOT.resolve()/'dist'
        for command in [['validate_library.py','--strict'],['tools/validate_literature.py']]:subprocess.run([sys.executable,'-X','utf8',*command],cwd=ROOT,check=True)
        sys.path.insert(0,str(ROOT));from tests.test_pages_build import test_pages_build_contains_only_public_assets
        test_pages_build_contains_only_public_assets()
        public=[p for p in (ROOT/'dist').rglob('*') if p.is_file()];assert len(public)==40 and all(p.suffix.lower()!='.pdf' and p.stat().st_size<25*1024**2 for p in public)
        if not r.get('deployment_commit'):
            assert common.git('branch','--show-current')=='main' and not common.git('diff','--cached','--name-only')
            covers=[d['cover'] for d in r['files']];front=['literature.json','logs.json',*covers];paths=front+['dist/'+v for v in front]
            assert set(common.git('-c','core.quotePath=false','diff','--name-only').splitlines())=={'literature.json','logs.json','dist/literature.json','dist/logs.json'}
            logs=json.loads((ROOT/'logs.json').read_text(encoding='utf-8'));old_logs=json.loads((ROOT/r['backup_directory']/'logs.json').read_text(encoding='utf-8'));assert logs[1:]==old_logs and logs[0]['batch_id']==r['batch_id']
            common.git('add','--',*paths);assert set(common.git('-c','core.quotePath=false','diff','--cached','--name-only').splitlines())==set(paths)
            for cover in covers:assert common.git('show',':'+cover,binary=True)==(ROOT/cover).read_bytes()
            common.git('diff','--cached','--check');common.git('commit','-m','Add nine opera libretto references with canonical composer links')
            r.update(deployment_commit=common.git('rev-parse','HEAD'),website_status='committed_waiting_for_push');common.dump(stage/'publication.json',r)
        common.git('push','origin','main');r['website_status']='awaiting_deployment';common.dump(stage/'publication.json',r);print(json.dumps(dict(pushed=r['deployment_commit'])),flush=True)
    credential=common.token()
    def api(path):
        with urlopen(Request(common.API+path,headers={'Authorization':'Bearer '+credential,'User-Agent':'MaoTongMusic-LibrettoFolderPublication','Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'}),timeout=30) as response:return json.load(response)
    deadline=time.monotonic()+600;previous=None
    while time.monotonic()<deadline:
        runs=[v for v in api('actions/runs?head_sha='+r['deployment_commit']+'&per_page=10')['workflow_runs'] if v['path']=='.github/workflows/deploy-pages.yml'];state=[(v['id'],v['status'],v['conclusion']) for v in runs]
        if state!=previous:print(json.dumps(dict(workflow=state)),flush=True);previous=state
        if runs and runs[0]['status']=='completed':assert runs[0]['conclusion']=='success','Deployment failed';break
        time.sleep(10)
    else:raise RuntimeError('Deployment pending; resume verification from receipt')
    run=runs[0];confirmed=[];confirmation_deadline=time.monotonic()+120
    while not confirmed and time.monotonic()<confirmation_deadline:
        deployments=api('deployments?sha='+r['deployment_commit']+'&per_page=10')
        for deployment in deployments:
            if deployment['environment']!='github-pages':continue
            statuses=api(f'deployments/{deployment["id"]}/statuses')
            if statuses and statuses[0]['state']=='success':confirmed.append(deployment['id'])
        if not confirmed:time.sleep(10)
    assert confirmed,'Pages deployment confirmation pending; resume verify-only'
    public_paths=sorted(p.relative_to(ROOT/'dist').as_posix() for p in (ROOT/'dist').rglob('*') if p.is_file());assert len(public_paths)==40 and not any(p.endswith('.pdf') for p in public_paths)
    def verify_file(name):
        expected=common.git('show',r['deployment_commit']+':dist/'+name,binary=True)
        with urlopen(Request(common.SITE+name+'?commit='+r['deployment_commit'][:12],headers={'Cache-Control':'no-cache','User-Agent':'MaoTongMusic-LibrettoFolderVerification/1.0'}),timeout=40) as response:content=response.read()
        assert content==expected,'Public asset mismatch: '+name
        return dict(path=name,sha256=hashlib.sha256(content).hexdigest(),bytes=len(content))
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:verified=list(pool.map(verify_file,public_paths))
    artifact=next(v for v in api(f'actions/runs/{run["id"]}/artifacts')['artifacts'] if v['name']=='github-pages');assert artifact['size_in_bytes']<25*1024**2
    r.update(status='deployed_http_verified',website_status='awaiting_browser_verification',verified_at=datetime.now(timezone.utc).isoformat(),workflow_url=run['html_url'],workflow_run=run['id'],deployment_ids=confirmed,artifact_bytes=artifact['size_in_bytes'],public_files=verified);common.dump(stage/'publication.json',r)
    print(json.dumps(dict(status=r['status'],public_files_verified=len(verified),artifact_bytes=artifact['size_in_bytes'])),flush=True)



def main():
    parser=argparse.ArgumentParser();parser.add_argument('--verify-only',action='store_true');args=parser.parse_args();stage=BASE/'literature';receipt=json.loads((stage/'publication.json').read_text(encoding='utf-8'));deploy_literature(stage,receipt,args.verify_only)


if __name__=='__main__':main()
