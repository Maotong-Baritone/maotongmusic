"""Read and render only the newly requested choir folder."""
import sys
import logging
from pathlib import Path
sys.path.append('C:/Users/yumao/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/Lib/site-packages')
import prepare_book_folder_20261030 as audit

audit.SOURCE=Path('C:/Users/yumao/Desktop/Sheetmusic/合唱')
audit.OUT=audit.ROOT/'output/local_sheetmusic/2026-10-31/choral_folder'
audit.RENDER=audit.ROOT/'tmp/pdfs/choral-folder-20261031'
ROOT=audit.ROOT
SOURCE=audit.SOURCE
OUT=audit.OUT
RENDER=audit.RENDER

if __name__=='__main__':
    logging.getLogger('pypdf').setLevel(logging.ERROR)
    audit.main()
