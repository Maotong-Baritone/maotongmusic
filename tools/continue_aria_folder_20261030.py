"""Resume the bounded aria publications after the first batch's visual verification."""
import json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'output/local_sheetmusic/2026-10-30/aria_folder'
for number in range(2,7):
    path=BASE/'batches'/f'{number:02d}'/'publication.json'
    if path.exists() and json.loads(path.read_text(encoding='utf-8')).get('website_status')=='verified_live':
        print(f'Batch {number} was already deployed and verified; skipping.',flush=True);continue
    print(f'Publishing aria batch {number}/6',flush=True)
    verify_args=['--verify-only'] if path.exists() and json.loads(path.read_text(encoding='utf-8')).get('deployment_commit') else []
    for script,args in [('publish_aria_folder_20261030.py',['--batch',str(number),'--execute']),('deploy_aria_folder_20261030.py',['--batch',str(number),*verify_args])]:
        subprocess.run([sys.executable,'-X','utf8',str(ROOT/'tools'/script),*args],cwd=ROOT,check=True)
print('All six batches uploaded, deployed and HTTP-verified.',flush=True)
