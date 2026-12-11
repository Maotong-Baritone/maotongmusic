"""Publish the reviewed Romantic-folder continuation with Wang Guya credit."""
import prepare_romantic_folder_20261104 as audit
import publish_baroque_folder_20261104 as publisher

ROOT, OUT, SOURCE, RENDER = audit.ROOT, audit.OUT, audit.SOURCE, audit.RENDER
BATCH_PREFIX = 'romantic-wang-guya-20261104'
INSTRUCTION = '继续整理上传，同样的投稿人'
publisher.ROOT, publisher.OUT, publisher.SOURCE, publisher.RENDER = ROOT, OUT, SOURCE, RENDER
publisher.BATCH_PREFIX, publisher.INSTRUCTION = BATCH_PREFIX, INSTRUCTION
original_freeze = publisher.freeze

def freeze(number):
    drafts = original_freeze(number)
    publisher.common.LOG_MESSAGE = (
        f'王顾亚投稿：新增浪漫主义时期资料文件夹声乐乐谱第{number}批，'
        f'共{len(drafts)}份、{sum(r["page_count"] for r in drafts)}页；'
        '采用原文与中文双语标题，保留总谱、声乐缩编、合唱及版本差异，暂译单独标注。'
    )
    return drafts

publisher.freeze = freeze
retired_hashes = publisher.retired_hashes

if __name__ == '__main__':
    publisher.main()
