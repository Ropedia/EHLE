"""Read and check prediction files.

A run is a folder with ``system.json`` and one ``<clip_id>.json`` per clip; see docs/predictions.md.
"""
from __future__ import annotations

import json
import os

SIDES = {"left": "L", "right": "R", "L": "L", "R": "R", None: None}
OWNER_MODES = ("probability", "wearer_only", "none")


def load_system(run_dir: str) -> dict:
    """``system.json`` with defaults filled in."""
    path = os.path.join(run_dir, "system.json")
    sysd = json.load(open(path)) if os.path.exists(path) else {}
    out = dict(sysd.get("outputs") or {})
    out.setdefault("score", True)
    out.setdefault("side", True)
    out.setdefault("owner", "none")
    out.setdefault("track_id", False)
    out.setdefault("kp2d", False)
    if out["owner"] not in OWNER_MODES:
        raise ValueError(f"{path}: outputs.owner must be one of {OWNER_MODES}")
    sysd["outputs"] = out
    sysd.setdefault("name", os.path.basename(os.path.normpath(run_dir)))
    sysd.setdefault("score_threshold", None)
    return sysd


def _hand(h: dict) -> dict | None:
    b = h.get("box")
    if not b or len(b) != 4 or not (b[2] > b[0] and b[3] > b[1]):
        return None
    p_other = h.get("p_other")
    if p_other is None and h.get("wearer") is not None:
        p_other = 0.0 if h["wearer"] else 1.0
    return {
        "box": [float(v) for v in b],
        "score": None if h.get("score") is None else float(h["score"]),
        "side": SIDES.get(h.get("side")),
        "p_other": None if p_other is None else float(p_other),
        "track_id": h.get("track_id"),
        "kp2d": h.get("kp2d"),
    }


def load_clip_predictions(run_dir: str, clip_id: str):
    """{view: {video frame: [hand, ...]}} or None when the clip has no file. A view that was not run is absent."""
    path = os.path.join(run_dir, f"{clip_id}.json")
    if not os.path.exists(path):
        return None
    d = json.load(open(path))
    out = {}
    for view in ("left", "right"):
        frames = d.get(view)
        if frames is None:
            continue
        out[view] = {int(fr["frame"]): [x for x in (_hand(h) for h in (fr.get("hands") or [])) if x] for fr in frames}
    return out


def check_run(run_dir: str, metadata: dict, reviewed: dict | None = None) -> list:
    """Problems found in a run folder (empty list = OK). ``reviewed``: {clip_id: [video frame, ...]} to check coverage."""
    problems = []
    try:
        sysd = load_system(run_dir)
    except Exception as e:  # noqa: BLE001
        return [str(e)]
    if not os.path.exists(os.path.join(run_dir, "system.json")):
        problems.append("system.json missing (defaults assumed)")
    for cid in sorted(metadata):
        path = os.path.join(run_dir, f"{cid}.json")
        if not os.path.exists(path):
            problems.append(f"{cid}: no prediction file (scored as no detections)")
            continue
        try:
            d = json.load(open(path))
        except Exception as e:  # noqa: BLE001
            problems.append(f"{cid}: unreadable ({e})")
            continue
        if d.get("clip_id") not in (None, cid):
            problems.append(f"{cid}: clip_id field is {d.get('clip_id')!r}")
        views = [v for v in ("left", "right") if d.get(v) is not None]
        if not views:
            problems.append(f"{cid}: neither 'left' nor 'right' present")
        for v in views:
            frames = {int(fr["frame"]) for fr in d[v]}
            if reviewed and cid in reviewed:
                miss = [f for f in reviewed[cid] if f not in frames]
                if miss:
                    problems.append(f"{cid} {v}: {len(miss)} reviewed frames without an entry (scored as empty, counted as missing)")
            for fr in d[v]:
                for h in fr.get("hands") or []:
                    if _hand(h) is None:
                        problems.append(f"{cid} {v} frame {fr['frame']}: invalid box {h.get('box')}")
                    if sysd["outputs"]["score"] and h.get("score") is None:
                        problems.append(f"{cid} {v} frame {fr['frame']}: missing score (system.json says outputs.score)")
                    if h.get("side") not in SIDES:
                        problems.append(f"{cid} {v} frame {fr['frame']}: side must be 'left', 'right' or null")
    return problems
