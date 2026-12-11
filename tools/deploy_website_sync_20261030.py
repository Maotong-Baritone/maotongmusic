"""One-time rollout of the R2-backed catalog reader and local sync control."""
import argparse,concurrent.futures,hashlib,json,subprocess,sys,time
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import URLError,HTTPError
import deploy_local_full_scores as common
ROOT=common.ROOT
BASE=ROOT/'output/website_sync/2026-10-30'
sys.path.insert(0,str(ROOT))

SOURCES=['.gitignore','README.md','admin_tool.py','website_sync.py','templates/website_sync_controls.html',
         'index.html','literature.html','js/app.js','js/literature.js','js/catalog-source.js','site-config.json',
         'tests/test_website_sync.py','tests/test_catalog_source.py','tests/test_submission_flow.py','tests/test_pages_build.py',
         '.github/workflows/deploy-pages.yml','data.json','logs.json','scores/声乐套曲/1765778286.pdf']
DIST=['dist/'+v for v in ['index.html','literature.html','js/app.js','js/literature.js','js/catalog-source.js','site-config.json','data.json','logs.json']]

def read(path):return json.loads(path.read_text(encoding='utf-8'))
def save(receipt):common.dump(BASE/'deployment.json',receipt)

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--verify-only',action='store_true');args=parser.parse_args()
    receipt=read(BASE/'deployment.json') if (BASE/'deployment.json').exists() else {}
    if not args.verify_only and not receipt.get('commit'):
        import website_sync
        assert website_sync.local_status(ROOT)['synced'],'Initialize and verify R2 snapshot before rollout'
        assert common.git('branch','--show-current')=='main' and not common.git('diff','--cached','--name-only')
        for command in [['validate_library.py','--strict'],['tools/validate_literature.py']]:
            subprocess.run([sys.executable,'-X','utf8',*command],cwd=ROOT,check=True)
        assert (ROOT/'dist').resolve()==ROOT.resolve()/'dist'
        from tests.test_pages_build import test_pages_build_contains_only_public_assets
        test_pages_build_contains_only_public_assets()
        public=[p for p in (ROOT/'dist').rglob('*') if p.is_file()]
        assert len(public)==41 and all(p.suffix.lower()!='.pdf' and p.stat().st_size<25*1024**2 for p in public)
        paths=SOURCES+DIST
        assert set(common.git('-c','core.quotePath=false','diff','--name-only').splitlines())<=set(paths)
        common.git('add','--',*paths)
        assert set(common.git('-c','core.quotePath=false','diff','--cached','--name-only').splitlines())==set(paths)
        common.git('diff','--cached','--check','--',*[p for p in paths if not p.endswith('.pdf')])
        common.git('commit','-m','Add local website sync with verified R2 catalog snapshots')
        receipt.update(commit=common.git('rev-parse','HEAD'),status='committed',paths=paths,static_file_count=41)
        save(receipt)
    if not args.verify_only:
        common.git('push','origin','main');receipt['status']='awaiting_deployment';save(receipt)
        print(json.dumps(dict(pushed=receipt['commit'])),flush=True)
    credential=common.token()
    def api(path):
        for attempt in range(4):
            try:
                with urlopen(Request(common.API+path,headers={'Authorization':'Bearer '+credential,
                      'User-Agent':'MaoTongMusic-WebsiteSyncRollout','Accept':'application/vnd.github+json'}),timeout=35) as response:return json.load(response)
            except (URLError,TimeoutError) as error:
                if isinstance(error,HTTPError) and error.code not in (408,429,500,502,503,504):raise
                if attempt==3:raise
                time.sleep(2**attempt)
    deadline=time.monotonic()+600;previous=None
    while time.monotonic()<deadline:
        runs=[r for r in api('actions/runs?head_sha='+receipt['commit']+'&per_page=10')['workflow_runs'] if r['path']=='.github/workflows/deploy-pages.yml']
        state=[(r['id'],r['status'],r['conclusion']) for r in runs]
        if state!=previous:print(json.dumps(dict(workflow=state)),flush=True);previous=state
        if runs and runs[0]['status']=='completed':
            assert runs[0]['conclusion']=='success';break
        time.sleep(10)
    else:raise RuntimeError('Deployment still pending; use --verify-only')
    run=runs[0];confirmed=[];deadline=time.monotonic()+120
    while not confirmed and time.monotonic()<deadline:
        for row in api('deployments?sha='+receipt['commit']+'&per_page=10'):
            if row['environment']!='github-pages':continue
            statuses=api(f'deployments/{row["id"]}/statuses')
            if statuses and statuses[0]['state']=='success':confirmed.append(row['id'])
        if not confirmed:time.sleep(10)
    assert confirmed,'Pages confirmation pending; use --verify-only'
    def check(path):
        expected=common.git('show',receipt['commit']+':dist/'+path,binary=True)
        for attempt in range(4):
            try:
                with urlopen(Request(common.SITE+path+'?commit='+receipt['commit'][:12],headers={'Cache-Control':'no-cache','User-Agent':'MaoTongMusic-WebsiteSyncVerify'}),timeout=45) as response:content=response.read()
                assert content==expected,'Public asset differs: '+path
                return dict(path=path,sha256=hashlib.sha256(content).hexdigest(),size=len(content))
            except (URLError,TimeoutError,AssertionError) as error:
                if isinstance(error,HTTPError) and error.code not in (408,429,500,502,503,504):raise
                if attempt==3:raise
                time.sleep(2**attempt)
    names=sorted(p.relative_to(ROOT/'dist').as_posix() for p in (ROOT/'dist').rglob('*') if p.is_file());assert len(names)==41
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:verified=list(pool.map(check,names))
    artifact=next(v for v in api(f'actions/runs/{run["id"]}/artifacts')['artifacts'] if v['name']=='github-pages')
    assert artifact['size_in_bytes']<25*1024**2
    receipt.update(status='verified_live',workflow_url=run['html_url'],workflow_run=run['id'],deployment_ids=confirmed,
                   public_files=verified,artifact_bytes=artifact['size_in_bytes'])
    save(receipt)
    print(json.dumps(dict(status=receipt['status'],commit=receipt['commit'],public_files=len(verified),artifact_bytes=receipt['artifact_bytes'])),flush=True)

if __name__=='__main__':main()
