"""Deploy and verify a completed, bounded foreign-vocal score import."""
import argparse
import hashlib
import json
import subprocess
import sys

import deploy_local_full_scores as deployment

ROOT=deployment.ROOT
BASE=ROOT/'output/local_sheetmusic/2026-10-29/foreign_vocal_books'
SETUP=['.gitignore','README.md','README_大型乐谱备份.md','admin_tool.py','validate_library.py',
       'tools/restore_score.py','tests/test_score_restore.py','tests/test_submission_flow.py']


def deploy(number,stage,receipt):
    assert receipt['public_pdf_verified_count']==receipt['local_catalog_count']==receipt['authorized_count']
    assert (ROOT/'dist').resolve()==ROOT.resolve()/'dist'
    for command in [['validate_library.py','--strict'],['tools/validate_literature.py'],['tools/build_pages.py']]:
        subprocess.run([sys.executable,'-X','utf8',*command],cwd=ROOT,check=True)
    if not receipt.get('deployment_commit'):
        git=deployment.git
        assert git('branch','--show-current')=='main'
        names=['scores/'+r['filename'] for r in receipt['files']]
        filenames=[name for name in names if (ROOT/name).stat().st_size<=100*1024**2]
        excluded=[name for name in names if name not in filenames]
        for name in excluded:
            assert name=='scores/乐谱书/曲集/2ba98d71-a3f3-56c0-9a9d-6c8c07254d99.pdf'
            assert git('-c','core.quotePath=false','check-ignore','--',name)==name
        text_paths=['data.json','logs.json','storage-manifest.json','dist/data.json','dist/logs.json']+(SETUP if number==1 else [])
        paths=filenames+text_paths
        staged=git('-c','core.quotePath=false','diff','--cached','--name-only').splitlines()
        assert not staged or set(staged)==set(paths),'Preserve unrelated staged work'
        git('add','--',*paths)
        staged=git('-c','core.quotePath=false','diff','--cached','--name-only').splitlines()
        assert set(staged)==set(paths),'Unexpected staged files'
        for row,name in zip(receipt['files'],names):
            local=(ROOT/name).read_bytes()
            assert hashlib.sha256(local).hexdigest()==row['sha256']
            if name in filenames:assert hashlib.sha256(git('show',':'+name,binary=True)).hexdigest()==row['sha256'],'Git changed PDF bytes'
        result=subprocess.run(['git','diff','--cached','--check','--',*text_paths],cwd=ROOT,capture_output=True)
        if result.returncode:raise RuntimeError(result.stdout.decode('utf-8',errors='replace')+result.stderr.decode('utf-8',errors='replace'))
        git('commit','-m',f'Add {receipt["authorized_count"]} reviewed foreign vocal scores (batch {number}/5)')
        receipt.update(deployment_commit=git('rev-parse','HEAD'),website_status='committed_waiting_for_push',
                       git_pdf_count=len(filenames),external_original_pdfs=excluded)
        deployment.dump(stage/'publication.json',receipt)
    deployment.git('push','origin','main')
    receipt['website_status']='awaiting_deployment';deployment.dump(stage/'publication.json',receipt)
    print(json.dumps({'pushed':receipt['deployment_commit'],'batch_id':receipt['batch_id']},ensure_ascii=False),flush=True)


def main():
    p=argparse.ArgumentParser();p.add_argument('--batch',type=int,choices=range(1,6),required=True);p.add_argument('--verify-only',action='store_true');args=p.parse_args()
    stage=BASE/'batches'/f'{args.batch:02d}';receipt=json.loads((stage/'publication.json').read_text(encoding='utf-8'))
    if not args.verify_only:deploy(args.batch,stage,receipt)
    deployment.verify(stage,receipt)


if __name__=='__main__':main()
