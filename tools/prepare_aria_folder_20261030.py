"""Audit and render the selected aria folder and its descendants."""
from pathlib import Path
import prepare_book_folder_20261030 as audit

audit.SOURCE=Path('C:/Users/yumao/Desktop/Sheetmusic/咏叹调')
audit.OUT=audit.ROOT/'output/local_sheetmusic/2026-10-30/aria_folder'
audit.RENDER=audit.ROOT/'tmp/pdfs/aria-folder-20261030'

if __name__=='__main__':audit.main()
