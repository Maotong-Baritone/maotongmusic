"""Reuse the read-only PDF audit for the next Wang Guya folder."""
from pathlib import Path
import prepare_baroque_folder_20261104 as audit

ROOT=audit.ROOT
SOURCE=Path('C:/Users/yumao/Desktop/浪漫主义时期  乐谱资料')
OUT=ROOT/'output/romantic_upload/2026-11-04'
RENDER=ROOT/'tmp/pdfs/romantic-20261104'
read=audit.read
save=audit.save
sha=audit.sha
audit.SOURCE=SOURCE
audit.OUT=OUT
audit.RENDER=RENDER

if __name__=='__main__':audit.main()
