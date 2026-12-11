"""Commit and verify only this bounded score import; PDFs stay out of Pages."""
import argparse
import hashlib
import json
import subprocess
import sys

import deploy_local_full_scores as deployment

ROOT=deployment.ROOT
BASE=ROOT/'output/local_sheetmusic/2026-10-29/chinese_vocal_books'


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--batch',type=int,choices=(1,2),required=True);parser.add_argument('--verify-only',action='store_true');args=parser.parse_args()
    stage=BASE/'batches'/f'{args.batch:02d}';receipt=json.loads((stage/'publication.json').read_text(encoding='utf-8'))
    assert receipt['public_pdf_verified_count']==receipt['local_catalog_count']==receipt['authorized_count']
    if not args.verify_only:
        assert (ROOT/'dist').resolve()==ROOT.resolve()/'dist'
        for command in [['validate_library.py','--strict'],['tools/validate_literature.py']]:
            subprocess.run([sys.executable,'-X','utf8',*command],cwd=ROOT,check=True)
        sys.path.insert(0,str(ROOT))
        from tests.test_pages_build import test_pages_build_contains_only_public_assets
        test_pages_build_contains_only_public_assets()
        assert len([p for p in (ROOT/'dist').rglob('*') if p.is_file()])==22
        assert all(p.suffix.lower()!='.pdf' and p.stat().st_size<25*1024**2 for p in (ROOT/'dist').rglob('*') if p.is_file())
        if not receipt.get('deployment_commit'):
            git=deployment.git;assert git('branch','--show-current')=='main'
            filenames=['scores/'+r['filename'] for r in receipt['files']]
            assert all((ROOT/p).stat().st_size<100*1024**2 for p in filenames)
            text_paths=['data.json','logs.json','storage-manifest.json','dist/data.json','dist/logs.json'];paths=filenames+text_paths
            staged=git('-c','core.quotePath=false','diff','--cached','--name-only').splitlines();assert not staged or set(staged)==set(paths)
            assert set(git('-c','core.quotePath=false','diff','--name-only').splitlines())==set(text_paths)
            git('add','--',*paths);assert set(git('-c','core.quotePath=false','diff','--cached','--name-only').splitlines())==set(paths)
            for row,name in zip(receipt['files'],filenames):assert hashlib.sha256(git('show',':'+name,binary=True)).hexdigest()==row['sha256'],'Git changed PDF bytes'
            git('diff','--cached','--check','--',*text_paths)
            git('commit','-m',f'Add {receipt["authorized_count"]} reviewed Chinese vocal scorebooks (batch {args.batch}/2)')
            receipt.update(deployment_commit=git('rev-parse','HEAD'),website_status='committed_waiting_for_push',git_pdf_count=len(filenames));deployment.dump(stage/'publication.json',receipt)
        deployment.git('push','origin','main');receipt['website_status']='awaiting_deployment';deployment.dump(stage/'publication.json',receipt)
        print(json.dumps(dict(pushed=receipt['deployment_commit'],batch_id=receipt['batch_id'])),flush=True)
    deployment.verify(stage,receipt)


if __name__=='__main__':main()
