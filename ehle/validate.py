"""Check a run folder before scoring.

    python -m ehle.validate --data DATA_ROOT --pred RUN_DIR
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from .data import load_metadata
from .predictions import check_run


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--pred", required=True)
    ap.add_argument("--max", type=int, default=50, help="problems to print")
    a = ap.parse_args(argv)
    meta = load_metadata(a.data)
    reviewed = {}
    for cid in meta:
        p = os.path.join(a.data, "clips", cid, "labels.json")
        if os.path.exists(p):
            reviewed[cid] = json.load(open(p))["reviewed_frames"]
    problems = check_run(a.pred, meta, reviewed)
    for p in problems[:a.max]:
        print(p)
    if len(problems) > a.max:
        print(f"... {len(problems) - a.max} more")
    print(f"{len(problems)} problem(s) in {a.pred}")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
