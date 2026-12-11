"""Publish only the reviewed Classical-folder batch with Wang Guya credit."""
import prepare_classical_folder_20261104 as audit
import publish_baroque_folder_20261104 as publisher

ROOT, OUT, SOURCE, RENDER = audit.ROOT, audit.OUT, audit.SOURCE, audit.RENDER
BATCH_PREFIX = 'classical-wang-guya-20261104'
INSTRUCTION = '继续上传该文件夹'
publisher.ROOT, publisher.OUT, publisher.SOURCE, publisher.RENDER = ROOT, OUT, SOURCE, RENDER
publisher.BATCH_PREFIX, publisher.INSTRUCTION = BATCH_PREFIX, INSTRUCTION
original_freeze = publisher.freeze

def freeze(number):
    drafts = original_freeze(number)
    publisher.common.LOG_MESSAGE = (
        f'王顾亚投稿：新增古典主义时期资料文件夹声乐乐谱第{number}批，'
        f'共{len(drafts)}份、{sum(r["page_count"] for r in drafts)}页；'
        '采用原文与中文双语标题，区分总谱、钢琴声乐谱、原作残篇与编者补配版，暂译单独标注。'
    )
    return drafts

publisher.freeze = freeze
retired_hashes = publisher.retired_hashes

if __name__ == '__main__':
    publisher.main()
