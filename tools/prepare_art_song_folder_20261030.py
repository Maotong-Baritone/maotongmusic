"""Audit and render the selected art-song folder without changing originals."""
from pathlib import Path
import logging
import prepare_book_folder_20261030 as audit

audit.SOURCE = Path('C:/Users/yumao/Desktop/Sheetmusic/艺术歌曲')
audit.OUT = audit.ROOT / 'output/local_sheetmusic/2026-10-30/art_song_folder'
audit.RENDER = audit.ROOT / 'tmp/pdfs/art-song-folder-20261030'

if __name__ == '__main__':
    logging.getLogger('pypdf').setLevel(logging.ERROR)
    audit.main()
