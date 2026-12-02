"""Session-level bootstrap confidence intervals.

A session is one device on one recording day within one source. Each resample draws as many sessions as there are, with
replacement, sums their counts and recomputes the measures; intervals are the 2.5th and 97.5th percentiles. Recall and
precision use denominators of at least one; resamples in which another measure or AP is undefined are left out. AP inside a
resample is computed from per-session histograms of detection confidence in 1,000 bins (an approximation of the exact AP).
"""
from __future__ import annotations

import collections

import numpy as np

from .matching import N_BINS, ap_from_histograms, score_histograms

KEYS = ("W_matched", "W", "tp", "fp", "side_ok", "side_n", "one_wearer_frames_unmatched", "one_wearer_frames", "O_matched", "O",
        "owner_ok", "owner_n", "O_claimed_wearer", "tracks_never_matched", "tracks", "dropouts", "tracks_seen", "kp_within@0.1",
        "kp_joints", "small_matched", "small", "partly_hidden_matched", "partly_hidden")


def _ratios(system: dict) -> dict:
    """measure -> (numerator keys, denominator keys, floor): floor 1 = denominator of at least one, 0 = skip empty resamples."""
    r = {"wearer_recall": (("W_matched",), ("W",), 1), "precision": (("tp",), ("tp", "fp"), 1),
         "side_accuracy": (("side_ok",), ("side_n",), 0),
         "unmatched_output_rate": (("one_wearer_frames_unmatched",), ("one_wearer_frames",), 0),
         "others_output_share": (("O_matched",), ("O",), 0),
         "never_matched_track_share": (("tracks_never_matched",), ("tracks",), 0),
         "dropouts_per_track": (("dropouts",), ("tracks_seen",), 0),
         "kp_recall@0.1": (("kp_within@0.1",), ("kp_joints",), 0),
         "small_recall": (("small_matched",), ("small",), 0),
         "partly_hidden_recall": (("partly_hidden_matched",), ("partly_hidden",), 0)}
    mode = system["outputs"]["owner"]
    if mode == "probability":
        r["owner_accuracy"] = (("owner_ok",), ("owner_n",), 0)
        r["others_as_wearer"] = (("O_claimed_wearer",), ("O",), 0)
    elif mode == "wearer_only":
        r["owner_accuracy"] = (("W_matched",), ("W_matched", "O_matched"), 0)
        r["others_as_wearer"] = (("O_matched",), ("O",), 0)
    if not system["outputs"]["side"]:
        r.pop("side_accuracy")
    if not system["outputs"].get("kp2d"):
        r.pop("kp_recall@0.1")
    return r


def session_intervals(results: list, session_of: dict, system: dict, n_boot: int = 1000, seed: int = 0) -> tuple:
    """({measure: [lo, hi]}, number of sessions) for wearer recall, precision, side accuracy, wearer AP50 and the other
    ratio measures of ``_ratios``."""
    has_score = system["outputs"]["score"]
    ratios = _ratios(system)
    sessions = sorted({session_of[r.clip_id] for r in results})
    index = {s: k for k, s in enumerate(sessions)}
    S = len(sessions)
    A = np.zeros((S, len(KEYS)))
    tp_h = np.zeros((S, N_BINS))
    fp_h = np.zeros((S, N_BINS))
    for r in results:
        k = index[session_of[r.clip_id]]
        A[k] += [r.counts.get(x, 0) for x in KEYS]
        if has_score and len(r.ap_rows.get("wearer", ())):
            t, f = score_histograms(r.ap_rows["wearer"])
            tp_h[k] += t
            fp_h[k] += f
    if S == 0 or n_boot <= 0:
        return {}, S
    rng = np.random.default_rng(seed)
    draws = collections.defaultdict(list)
    for _ in range(n_boot):
        pick = rng.integers(0, S, S)
        a = dict(zip(KEYS, A[pick].sum(0)))
        for name, (num, den, floor) in ratios.items():
            d = sum(a[x] for x in den)
            if d > 0 or floor:
                draws[name].append(sum(a[x] for x in num) / max(d, floor))
        if has_score:
            v = ap_from_histograms(tp_h[pick].sum(0), fp_h[pick].sum(0), a["W"])
            if np.isfinite(v):
                draws["wearer_ap50"].append(v)
    return {k: [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))] for k, v in draws.items() if v}, S
