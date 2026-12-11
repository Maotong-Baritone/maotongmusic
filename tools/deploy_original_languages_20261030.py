"""Deploy twelve metadata corrections without replacing any PDFs."""
import argparse,concurrent.futures,hashlib,json,subprocess,sys,time
from datetime import datetime,timezone
from urllib.request import Request,urlopen
from urllib.error import HTTPError,URLError
import deploy_local_full_scores as common
ROOT=common.ROOT
BASE=ROOT/'output/local_sheetmusic/2026-10-30/original_language_correction'
def deploy(stage,r,verify_only):
    assert r['updated_count']==12 and r['pdf_files_unchanged']
    if not verify_only:
        assert (ROOT/'dist').resolve()==ROOT.resolve()/'dist'
        for command in [['validate_library.py','--strict'],['tools/validate_literature.py']]:subprocess.run([sys.executable,'-X','utf8',*command],cwd=ROOT,check=True)
        sys.path.insert(0,str(ROOT));from tests.test_pages_build import test_pages_build_contains_only_public_assets
        test_pages_build_contains_only_public_assets()
        public=[p for p in (ROOT/'dist').rglob('*') if p.is_file()];assert len(public)==40 and all(p.suffix.lower()!='.pdf' and p.stat().st_size<25*1024**2 for p in public)
        if not r.get('deployment_commit'):
            assert common.git('branch','--show-current')=='main' and not common.git('diff','--cached','--name-only')
            paths=['data.json','logs.json','dist/data.json','dist/logs.json','AGENTS.md']
            assert set(common.git('-c','core.quotePath=false','diff','--name-only').splitlines())==set(paths[:-1])
            common.git('add','--',*paths)
            assert set(common.git('-c','core.quotePath=false','diff','--cached','--name-only').splitlines())==set(paths)
            common.git('diff','--cached','--check','--',*paths)
            common.git('commit','-m','Classify vocal excerpts by original language instead of translated underlay')
            r.update(deployment_commit=common.git('rev-parse','HEAD'),website_status='committed_waiting_for_push');common.dump(stage/'publication.json',r)
        common.git('push','origin','main');r['website_status']='awaiting_deployment';common.dump(stage/'publication.json',r);print(json.dumps(dict(pushed=r['deployment_commit'],correction_id=r['correction_id'])),flush=True)
    credential=common.token()
    def api(path):
        with urlopen(Request(common.API+path,headers={'Authorization':'Bearer '+credential,'User-Agent':'MaoTongMusic-OriginalLanguagePublication','Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'}),timeout=35) as response:return json.load(response)
    deadline=time.monotonic()+600;previous=None
    while time.monotonic()<deadline:
        runs=[v for v in api('actions/runs?head_sha='+r['deployment_commit']+'&per_page=10')['workflow_runs'] if v['path']=='.github/workflows/deploy-pages.yml'];state=[(v['id'],v['status'],v['conclusion']) for v in runs]
        if state!=previous:print(json.dumps(dict(workflow=state,correction_id=r['correction_id'])),flush=True);previous=state
        if runs and runs[0]['status']=='completed':assert runs[0]['conclusion']=='success','Deployment failed';break
        time.sleep(10)
    else:raise RuntimeError('Deployment pending; resume verification from receipt')
    run=runs[0];confirmed=[];deadline=time.monotonic()+120
    while not confirmed and time.monotonic()<deadline:
        for deployment in api('deployments?sha='+r['deployment_commit']+'&per_page=10'):
            if deployment['environment']!='github-pages':continue
            statuses=api(f'deployments/{deployment["id"]}/statuses')
            if statuses and statuses[0]['state']=='success':confirmed.append(deployment['id'])
        if not confirmed:time.sleep(10)
    assert confirmed,'Pages confirmation pending; resume verify-only'
    pages=api('pages');assert pages['build_type']=='workflow' and pages['html_url']==common.SITE
    names=sorted(p.relative_to(ROOT/'dist').as_posix() for p in (ROOT/'dist').rglob('*') if p.is_file());assert len(names)==40 and not any(n.endswith('.pdf') for n in names)
    def verify_file(name):
        expected=common.git('show',r['deployment_commit']+':dist/'+name,binary=True)
        for attempt in range(4):
            try:
                with urlopen(Request(common.SITE+name+'?commit='+r['deployment_commit'][:12],headers={'Cache-Control':'no-cache','User-Agent':'MaoTongMusic-OriginalLanguageVerification/1.0'}),timeout=45) as response:content=response.read()
                break
            except (URLError,TimeoutError) as error:
                if isinstance(error,HTTPError) and error.code not in (408,429,500,502,503,504):raise
                if attempt==3:raise
                time.sleep(2**attempt)
        assert content==expected,'Public asset mismatch: '+name
        return dict(path=name,sha256=hashlib.sha256(content).hexdigest(),bytes=len(content))
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:verified=list(pool.map(verify_file,names))
    online=json.loads((ROOT/'dist/data.json').read_text(encoding='utf-8'));changes=json.loads((BASE/'changes.json').read_text(encoding='utf-8'))['changes'];by_id={v['public_id']:v for v in online};assert len(online)==5230 and all(by_id[c['public_id']]==c['after'] for c in changes)
    artifact=next(v for v in api(f'actions/runs/{run["id"]}/artifacts')['artifacts'] if v['name']=='github-pages');assert artifact['size_in_bytes']<25*1024**2
    r.update(website_status='verified_live',website_updated_count=r['updated_count'],website_verified_at=datetime.now(timezone.utc).isoformat(),workflow_url=run['html_url'],workflow_run=run['id'],deployment_ids=confirmed,artifact_bytes=artifact['size_in_bytes'],public_files=verified,catalog_total=len(online));common.dump(stage/'publication.json',r)
    print(json.dumps(dict(status='verified_live',correction_id=r['correction_id'],updated_count=r['updated_count'],catalog_total=len(online),public_files_verified=len(verified),artifact_bytes=artifact['size_in_bytes'])),flush=True)
def main():
    p=argparse.ArgumentParser();p.add_argument('--verify-only',action='store_true');a=p.parse_args();deploy(BASE,json.loads((BASE/'publication.json').read_text(encoding='utf-8')),a.verify_only)
if __name__=='__main__':main()
