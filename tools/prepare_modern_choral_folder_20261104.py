"""Read-only audit of the supplied modern choral folder."""
from pathlib import Path
import prepare_baroque_folder_20261104 as audit
ROOT = audit.ROOT
SOURCE = Path('C:/Users/yumao/Desktop/近现代合唱乐谱')
OUT = ROOT/'output/modern_choral_upload/2026-11-04'
RENDER = ROOT/'tmp/pdfs/modern-choral-20261104'
read, save, sha = audit.read, audit.save, audit.sha
audit.SOURCE, audit.OUT, audit.RENDER = SOURCE, OUT, RENDER
if __name__ == '__main__':audit.main()
