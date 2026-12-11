"""Deploy the complete reviewed art-song folder in one Pages release."""
import argparse,concurrent.futures,hashlib,json,subprocess,sys,time
from datetime import datetime,timezone
from urllib.request import Request,urlopen
from urllib.error import HTTPError,URLError
import deploy_local_full_scores as common
ROOT=common.ROOT
BASE=ROOT/'output/local_sheetmusic/2026-10-30/art_song_folder'
def deploy(stage,r,verify_only):
    assert r['public_pdf_verified_count']==r['local_catalog_count']==r['authorized_count']
    if not verify_only:
        assert (ROOT/'dist').resolve()==ROOT.resolve()/'dist'
        sync_literature_references()
        subprocess.run([sys.executable,'-X','utf8','-m','unittest','tests.test_score_restore','tests.test_frontend_contract','tests.test_composer_navigation','tests.test_literature','tests.test_submission_flow.SubmissionFlowTest.test_deprecated_compound_languages_are_not_admin_options'],cwd=ROOT,check=True)
        for command in [['validate_library.py','--strict'],['tools/validate_literature.py']]:subprocess.run([sys.executable,'-X','utf8',*command],cwd=ROOT,check=True)
        sys.path.insert(0,str(ROOT));from tests.test_pages_build import test_pages_build_contains_only_public_assets
        test_pages_build_contains_only_public_assets()
        public=[p for p in (ROOT/'dist').rglob('*') if p.is_file()];assert len(public)==40 and all(p.suffix.lower()!='.pdf' and p.stat().st_size<25*1024**2 for p in public)
        if not r.get('deployment_commit'):
            assert common.git('branch','--show-current')=='main' and not common.git('diff','--cached','--name-only')
            front=['data.json','logs.json','storage-manifest.json','dist/data.json','dist/logs.json','admin_tool.py','validate_library.py','js/app.js','dist/js/app.js','tests/test_composer_navigation.py']
            if (ROOT/'literature.json').read_bytes()!=(BASE/'baseline/literature.json').read_bytes():front+=['literature.json','dist/literature.json']
            assert set(common.git('-c','core.quotePath=false','diff','--name-only').splitlines())==set(front)
            filenames=['scores/'+v['filename'] for v in r['files'] if (ROOT/'scores'/v['filename']).stat().st_size<100*1024**2]
            omitted=['scores/'+v['filename'] for v in r['files'] if (ROOT/'scores'/v['filename']).stat().st_size>=100*1024**2]
            paths=filenames+front
            common.git('add','--',*paths);assert set(common.git('-c','core.quotePath=false','diff','--cached','--name-only').splitlines())==set(paths)
            for row in r['files']:
                name='scores/'+row['filename']
                if name in filenames:assert hashlib.sha256(common.git('show',':'+name,binary=True)).hexdigest()==row['sha256']
            common.git('diff','--cached','--check','--',*front);common.git('commit','-m',f'Add {r["authorized_count"]} reviewed art-song folder scores ({r["batch_id"]})')
            r.update(deployment_commit=common.git('rev-parse','HEAD'),website_status='committed_waiting_for_push',git_pdf_count=len(filenames),r2_only_git_omissions=omitted);common.dump(stage/'deployment.json',r)
        common.git('push','origin','main');r['website_status']='awaiting_deployment';common.dump(stage/'deployment.json',r);print(json.dumps(dict(pushed=r['deployment_commit'],batch_id=r['batch_id'])),flush=True)
    credential=common.token()
    def api(path):
        with urlopen(Request(common.API+path,headers={'Authorization':'Bearer '+credential,'User-Agent':'MaoTongMusic-AriaFolderPublication','Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'}),timeout=35) as response:return json.load(response)
    deadline=time.monotonic()+600;previous=None
    while time.monotonic()<deadline:
        runs=[v for v in api('actions/runs?head_sha='+r['deployment_commit']+'&per_page=10')['workflow_runs'] if v['path']=='.github/workflows/deploy-pages.yml'];state=[(v['id'],v['status'],v['conclusion']) for v in runs]
        if state!=previous:print(json.dumps(dict(workflow=state,batch_id=r['batch_id'])),flush=True);previous=state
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
                with urlopen(Request(common.SITE+name+'?commit='+r['deployment_commit'][:12],headers={'Cache-Control':'no-cache','User-Agent':'MaoTongMusic-AriaFolderVerification/1.0'}),timeout=45) as response:content=response.read()
                break
            except (URLError,TimeoutError) as error:
                if isinstance(error,HTTPError) and error.code not in (408,429,500,502,503,504):raise
                if attempt==3:raise
                time.sleep(2**attempt)
        assert content==expected,'Public asset mismatch: '+name
        return dict(path=name,sha256=hashlib.sha256(content).hexdigest(),bytes=len(content))
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:verified=list(pool.map(verify_file,names))
    online=json.loads((ROOT/'dist/data.json').read_text(encoding='utf-8'));assert sum(v.get('import_batch_id') in r['batch_ids'] for v in online)==r['authorized_count']
    artifact=next(v for v in api(f'actions/runs/{run["id"]}/artifacts')['artifacts'] if v['name']=='github-pages');assert artifact['size_in_bytes']<25*1024**2
    r.update(website_status='verified_live',website_published_count=r['authorized_count'],website_verified_at=datetime.now(timezone.utc).isoformat(),workflow_url=run['html_url'],workflow_run=run['id'],deployment_ids=confirmed,artifact_bytes=artifact['size_in_bytes'],public_files=verified,catalog_total=len(online));common.dump(stage/'deployment.json',r)
    print(json.dumps(dict(status='verified_live',batch_id=r['batch_id'],published_count=r['authorized_count'],catalog_total=len(online),public_files_verified=len(verified),artifact_bytes=artifact['size_in_bytes'])),flush=True)
def git_long(*args,binary=False):
    result=subprocess.run(['git','-c','core.excludesFile='+str(ROOT/'.gitignore'),*args],cwd=ROOT,capture_output=True,timeout=900)
    if result.returncode:raise RuntimeError(result.stderr.decode('utf-8',errors='replace')[:1200])
    return result.stdout if binary else result.stdout.decode('utf-8').strip()
common.git=git_long

def sync_literature_references():
    sys.path.insert(0,str(ROOT));from tests.test_composer_navigation import PRELUDE
    script=PRELUDE+"console.log(JSON.stringify(evaluate('Array.from(composerDirectory.keys())')));"
    run=subprocess.run(['node','-e',script],cwd=ROOT,capture_output=True,text=True,check=True)
    ids=set(json.loads(run.stdout));path=ROOT/'literature.json';library=json.loads(path.read_text(encoding='utf-8'));changes=[]
    for book in library['documents']:
        for person in book['related_composers']:
            present=person['id'] in ids
            if person['has_scores']!=present:
                changes.append(dict(book=book['title'],composer_id=person['id'],before=person['has_scores'],after=present));person['has_scores']=present
    if changes:path.write_text(json.dumps(library,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    if changes or not (BASE/'literature_link_updates.json').exists():common.dump(BASE/'literature_link_updates.json',changes)
    print(json.dumps(dict(literature_link_updates=len(changes)),ensure_ascii=False),flush=True)

def main():
    p=argparse.ArgumentParser();p.add_argument('--verify-only',action='store_true');a=p.parse_args();path=BASE/'deployment.json'
    if path.exists():receipt=json.loads(path.read_text(encoding='utf-8'))
    else:
        batches=[json.loads((BASE/'batches'/f'{n:02d}'/'publication.json').read_text(encoding='utf-8')) for n in range(1,37)]
        assert all(r['authorized_count']==r['storage_verified_count']==r['public_pdf_verified_count']==r['local_catalog_count'] for r in batches)
        files=[v for r in batches for v in r['files']];assert len(files)==len({v['public_id'] for v in files})==352
        receipt=dict(batch_id='art-song-folder-20261030',batch_ids=[r['batch_id'] for r in batches],authorized_count=352,storage_verified_count=352,public_pdf_verified_count=352,local_catalog_count=352,files=files,website_status='awaiting_deployment');common.dump(path,receipt)
    deploy(BASE,receipt,a.verify_only)
    # deploy() persists the master receipt as publication.json during its resumable stages.
    common.dump(path,receipt)
    for n in range(1,37):
        target=BASE/'batches'/f'{n:02d}'/'publication.json';r=json.loads(target.read_text(encoding='utf-8'))
        for key in ['deployment_commit','website_status','website_verified_at','workflow_url','workflow_run','deployment_ids','artifact_bytes','catalog_total']:r[key]=receipt[key]
        r['website_published_count']=r['authorized_count'];common.dump(target,r)
if __name__=='__main__':main()
