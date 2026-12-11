"""Continue the explicitly authorized remaining batches without overlapping writes."""
from pathlib import Path
from datetime import datetime, timezone
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/local_sheetmusic/2026-10-29/full_scores'


def state(batch, step, **extra):
    data = {'batch': batch, 'step': step, 'updated_at': datetime.now(timezone.utc).isoformat(), **extra}
    (OUT / 'pipeline_status.json').write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(data, ensure_ascii=False), flush=True)


def main():
    current = None
    step = None
    try:
        for current in range(2, 7):
            previous = json.loads((OUT / 'batches' / f'{current-1:02d}' / 'publication.json').read_text(encoding='utf-8'))
            assert previous['website_status'] == 'verified_live', 'Finish previous deployment first'
            step = 'preflight'
            state(current, step)
            command = [sys.executable, '-X', 'utf8', 'tools/publish_local_full_scores.py', '--batch', str(current)]
            subprocess.run(command, cwd=ROOT, check=True)
            step = 'uploading_and_verifying_pdfs'
            state(current, step)
            subprocess.run(command + ['--execute'], cwd=ROOT, check=True)
            step = 'deploying_and_verifying_website'
            state(current, step)
            subprocess.run([sys.executable, '-X', 'utf8', 'tools/deploy_local_full_scores.py', '--batch', str(current)], cwd=ROOT, check=True)
            state(current, 'verified_live')
    except Exception:
        state(current, 'stopped_for_recovery', failed_step=step)
        raise
    state(6, 'all_batches_verified_live')


if __name__ == '__main__':
    main()
