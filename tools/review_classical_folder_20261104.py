"""Generate title/boundary and whole-document review sheets."""
import argparse
import review_romantic_folder_20261104 as review
from prepare_classical_folder_20261104 import OUT, RENDER
review.OUT, review.RENDER = OUT, RENDER
if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--headers', action='store_true')
    args=parser.parse_args()
    review.headers() if args.headers else review.contacts()
