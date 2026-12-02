"""Score a run folder against the benchmark labels.

    python -m ehle.evaluate --data DATA_ROOT --pred RUN_DIR [--views left right] [--window event] [--out results.json]

Writes one JSON with, per view, metrics for every group (all, source, condition, sublabel, reference set), 95 % session
bootstrap intervals (wearer AP50, recall, precision, side accuracy and the other ratio measures of ``bootstrap._ratios``),
and the number of sessions per group. Groups with fewer than 30 sessions are flagged ``ranked: false``.
``--window event`` scores only the reviewed frames inside each clip's ``event_window`` (whole clip when it has none).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

from . import __version__
from .bootstrap import session_intervals
from .conditions import clip_groups
from .data import load_clip, load_metadata
from .matching import CRITERIA
from .metrics import cross_view_counts, score_clip_view, summarize
from .predictions import load_clip_predictions, load_system

MIN_RANKED_SESSIONS = 30
_CTX = {}


WINDOWS = ("clip", "event")


def _init(root, run_dir, system, criterion, views, kp_reference="reviewed", window="clip"):
    _CTX.update(root=root, run_dir=run_dir, system=system, criterion=criterion, views=views, meta=load_metadata(root), kp=kp_reference,
                window=window)


def _score(clip_id):
    c = _CTX
    clip = load_clip(c["root"], c["meta"][clip_id], c["kp"])
    preds = load_clip_predictions(c["run_dir"], clip_id)
    win = clip.meta.get("event_window") if c["window"] == "event" else None
    out = {v: score_clip_view(clip, preds, v, c["system"], c["criterion"], win) for v in c["views"]}
    if "left" in out and set(c["views"]) >= {"left", "right"}:
        out["left"].counts.update(cross_view_counts(clip, preds, c["system"], c["criterion"]))
    return clip_id, out


def evaluate(root: str, run_dir: str, views=("left",), criterion: str = "iou50", n_boot: int = 1000, workers: int = 8,
             clip_ids=None, kp_reference: str = "reviewed", window: str = "clip", extra_groups: dict | None = None) -> dict:
    """Score a run. ``extra_groups`` = {group name: [clip_id, ...]} adds groups to the standard ones."""
    if window not in WINDOWS:
        raise ValueError(f"window must be one of {WINDOWS}")
    meta = load_metadata(root)
    if clip_ids is not None:
        meta = {k: meta[k] for k in clip_ids}
    system = load_system(run_dir)
    ids = sorted(meta)
    if workers > 1:
        with ProcessPoolExecutor(workers, initializer=_init,
                                 initargs=(root, run_dir, system, criterion, views, kp_reference, window)) as ex:
            scored = dict(ex.map(_score, ids, chunksize=16))
    else:
        _init(root, run_dir, system, criterion, views, kp_reference, window)
        scored = dict(map(_score, ids))
    session_of = {cid: m["session"] for cid, m in meta.items()}
    groups = clip_groups(meta)
    for g, cids in (extra_groups or {}).items():
        groups[g] = sorted(c for c in cids if c in meta)
    report = {"benchmark_version": __version__, "system": system, "criterion": criterion, "kp_reference": kp_reference,
              "window": window, "views": {}}
    for v in views:
        rs = {cid: scored[cid][v] for cid in ids}
        if all(r.missing for r in rs.values()):
            report["views"][v] = {"status": "not run"}
            continue
        vout = {"missing_clips": sorted(cid for cid, r in rs.items() if r.missing), "groups": {}}
        for g, cids in groups.items():
            cids = [c for c in cids if c in rs]
            res = [rs[c] for c in cids]
            ci, n_sess = session_intervals(res, session_of, system, n_boot)
            vout["groups"][g] = {**summarize(res, system), "ci95": ci, "sessions": n_sess, "ranked": n_sess >= MIN_RANKED_SESSIONS}
        report["views"][v] = vout
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True, help="benchmark root (metadata/ and clips/)")
    ap.add_argument("--pred", required=True, help="run folder: system.json + <clip_id>.json")
    ap.add_argument("--views", nargs="+", default=["left"], choices=["left", "right"])
    ap.add_argument("--criterion", default="iou50", choices=CRITERIA)
    ap.add_argument("--kp-reference", default="reviewed", choices=["reviewed", "corrected", "all"],
                    help="PCK reference keypoints by kp_status (default: reviewer corrected or confirmed)")
    ap.add_argument("--window", default="clip", choices=WINDOWS,
                    help="clip: all reviewed frames (default); event: only frames inside each clip's event_window")
    ap.add_argument("--boot", type=int, default=1000, help="bootstrap resamples (0 = no intervals)")
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--out", default=None, help="output JSON (default: <pred>/results.json)")
    a = ap.parse_args(argv)
    rep = evaluate(a.data, a.pred, tuple(a.views), a.criterion, a.boot, a.workers, kp_reference=a.kp_reference, window=a.window)
    out = a.out or os.path.join(a.pred, "results.json")
    with open(out, "w") as f:
        json.dump(rep, f, indent=1)
    from .report import headline_table
    print(headline_table(rep), file=sys.stdout)
    print(f"\nwritten {out}")


if __name__ == "__main__":
    main()
