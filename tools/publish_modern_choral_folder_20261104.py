"""Publish only the reviewed modern choral-folder batch with Wang Guya credit."""
import prepare_modern_choral_folder_20261104 as audit
import publish_baroque_folder_20261104 as publisher

ROOT, OUT, SOURCE, RENDER = audit.ROOT, audit.OUT, audit.SOURCE, audit.RENDER
BATCH_PREFIX = 'modern-choral-wang-guya-20261104'
INSTRUCTION = '继续上传'
publisher.ROOT, publisher.OUT, publisher.SOURCE, publisher.RENDER = ROOT, OUT, SOURCE, RENDER
publisher.BATCH_PREFIX, publisher.INSTRUCTION = BATCH_PREFIX, INSTRUCTION
original_freeze = publisher.freeze

def freeze(number):
    drafts = original_freeze(number)
    publisher.common.LOG_MESSAGE = (
        f'王顾亚投稿：新增近现代合唱资料文件夹乐谱第{number}批，'
        f'共{len(drafts)}份、{sum(r["page_count"] for r in drafts)}页；'
        '采用原文与中文双语标题，区分声部、合订范围、实际演唱语言及钢琴声乐缩编版本，暂译单独标注。'
    )
    return drafts

publisher.freeze = freeze
retired_hashes = publisher.retired_hashes

if __name__ == '__main__':
    publisher.main()
