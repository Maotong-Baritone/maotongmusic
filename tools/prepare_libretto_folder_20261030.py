"""Read, hash, inspect and render only the user-selected libretto folder."""
from pathlib import Path
import prepare_book_folder_20261030 as audit

audit.SOURCE=Path('C:/Users/yumao/Desktop/Sheetmusic/剧本')
audit.OUT=audit.ROOT/'output/local_sheetmusic/2026-10-30/libretto_folder'
audit.RENDER=audit.ROOT/'tmp/pdfs/libretto-folder-20261030'

if __name__=='__main__':audit.main()
