"""Read-only audit for the Classical-folder continuation."""
from pathlib import Path
import prepare_baroque_folder_20261104 as audit
ROOT = audit.ROOT
SOURCE = Path('C:/Users/yumao/Desktop/古典主义时期乐谱资料')
OUT = ROOT/'output/classical_upload/2026-11-04'
RENDER = ROOT/'tmp/pdfs/classical-20261104'
read, save, sha = audit.read, audit.save, audit.sha
audit.SOURCE, audit.OUT, audit.RENDER = SOURCE, OUT, RENDER
if __name__ == '__main__':
    audit.main()
