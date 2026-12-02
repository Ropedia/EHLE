"""Box geometry, matching criteria and average precision.

Boxes are ``[x1, y1, x2, y2]`` in scoring coordinates (see ``data.ScoringFrame``).
"""
from __future__ import annotations

import numpy as np
from scipy.optimize import linear_sum_assignment

CRITERIA = ("iou50", "iou30", "centre")
INVALID_COST = 1e6


def iou_matrix(dets, gts) -> np.ndarray:
    """IoU between every detection box and every reference box, shape (len(dets), len(gts))."""
    if len(dets) == 0 or len(gts) == 0:
        return np.zeros((len(dets), len(gts)))
    d = np.asarray(dets, float)
    g = np.asarray(gts, float)
    ix = np.clip(np.minimum(d[:, None, 2], g[None, :, 2]) - np.maximum(d[:, None, 0], g[None, :, 0]), 0, None)
    iy = np.clip(np.minimum(d[:, None, 3], g[None, :, 3]) - np.maximum(d[:, None, 1], g[None, :, 1]), 0, None)
    inter = ix * iy
    area_d = (d[:, 2] - d[:, 0]) * (d[:, 3] - d[:, 1])
    area_g = (g[:, 2] - g[:, 0]) * (g[:, 3] - g[:, 1])
    union = area_d[:, None] + area_g[None, :] - inter
    return np.where(union > 0, inter / np.maximum(union, 1e-9), 0.0)


def centre_inside(dets, gts) -> np.ndarray:
    """True where the detection's centre lies inside the reference box (boundary included)."""
    if len(dets) == 0 or len(gts) == 0:
        return np.zeros((len(dets), len(gts)), bool)
    d = np.asarray(dets, float)
    g = np.asarray(gts, float)
    cx = (d[:, 0] + d[:, 2]) / 2
    cy = (d[:, 1] + d[:, 3]) / 2
    return ((cx[:, None] >= g[None, :, 0]) & (cx[:, None] <= g[None, :, 2])
            & (cy[:, None] >= g[None, :, 1]) & (cy[:, None] <= g[None, :, 3]))


def centre_distance(dets, gts) -> np.ndarray:
    """Distance between box centres, divided by the reference box diagonal."""
    if len(dets) == 0 or len(gts) == 0:
        return np.zeros((len(dets), len(gts)))
    d = np.asarray(dets, float)
    g = np.asarray(gts, float)
    dc = np.stack([(d[:, 0] + d[:, 2]) / 2, (d[:, 1] + d[:, 3]) / 2], 1)
    gc = np.stack([(g[:, 0] + g[:, 2]) / 2, (g[:, 1] + g[:, 3]) / 2], 1)
    diag = np.hypot(g[:, 2] - g[:, 0], g[:, 3] - g[:, 1]) + 1e-6
    return np.linalg.norm(dc[:, None] - gc[None], axis=2) / diag[None]


def valid_and_cost(criterion: str, dets, gts):
    """(valid[d, g], cost[d, g]) for a matching criterion.

    ``iou50`` / ``iou30``: valid when IoU >= 0.5 / 0.3, cost 1 - IoU.
    ``centre``: valid when the detection centre is inside the reference box, cost = normalised centre distance.
    """
    if criterion == "centre":
        return centre_inside(dets, gts), centre_distance(dets, gts)
    if criterion not in ("iou50", "iou30"):
        raise ValueError(f"unknown criterion {criterion!r}")
    m = iou_matrix(dets, gts)
    return m >= (0.5 if criterion == "iou50" else 0.3), 1.0 - m


def hungarian(dets, gts, criterion: str = "iou50") -> dict[int, int]:
    """One-to-one matching {detection index: reference index}.

    Pairs that fail the criterion get cost 1e6; the full assignment is solved and failing pairs are discarded.
    """
    if len(dets) == 0 or len(gts) == 0:
        return {}
    valid, cost = valid_and_cost(criterion, dets, gts)
    rows, cols = linear_sum_assignment(np.where(valid, cost, INVALID_COST))
    return {int(r): int(c) for r, c in zip(rows, cols) if valid[r, c]}


def greedy_ap_rows(dets, targets, ignores, criterion: str = "iou50"):
    """COCO-style greedy matching for AP on one image.

    ``dets``: list of (score, box). Detections are taken in descending score; each takes the unused valid target with the
    lowest cost. An unmatched detection that meets the criterion with an ignore region is dropped; any other unmatched
    detection is a false positive. Returns a list of (score, 1 for true positive / 0 for false positive).
    """
    if not dets:
        return []
    order = sorted(range(len(dets)), key=lambda k: -dets[k][0])
    boxes = [dets[k][1] for k in order]
    if targets:
        vt, ct = valid_and_cost(criterion, boxes, targets)
    vi = valid_and_cost(criterion, boxes, ignores)[0] if ignores else None
    used = np.zeros(len(targets), bool)
    rows = []
    for r, k in enumerate(order):
        score = dets[k][0]
        if targets:
            cand = np.nonzero(vt[r] & ~used)[0]
            if len(cand):
                used[cand[np.argmin(ct[r, cand])]] = True
                rows.append((score, 1))
                continue
        if vi is not None and vi[r].any():
            continue
        rows.append((score, 0))
    return rows


def _interpolated_ap(ctp: np.ndarray, cfp: np.ndarray, n_gt: int) -> float:
    recall = ctp / n_gt
    precision = ctp / np.maximum(ctp + cfp, 1e-9)
    precision = np.maximum.accumulate(precision[::-1])[::-1]
    points = np.linspace(0, 1, 101)
    idx = np.searchsorted(recall, points, side="left")
    q = np.where(idx < len(precision), precision[np.minimum(idx, len(precision) - 1)], 0.0)
    return float(q.mean())


def average_precision(rows: np.ndarray, n_gt: int):
    """101-point interpolated AP from pooled (score, tp) rows. None when there is no reference box; 0 without detections.

    Detections with equal confidence are evaluated together: the precision-recall curve has one point per distinct score, so
    AP does not depend on the order of clips or frames.
    """
    if n_gt <= 0:
        return None
    if len(rows) == 0:
        return 0.0
    rows = np.asarray(rows, float).reshape(-1, 2)
    order = np.argsort(-rows[:, 0], kind="mergesort")
    scores, tp = rows[order, 0], rows[order, 1]
    ctp, cfp = np.cumsum(tp), np.cumsum(1 - tp)
    block_end = np.r_[scores[1:] != scores[:-1], True]
    return _interpolated_ap(ctp[block_end], cfp[block_end], n_gt)


N_BINS = 1000


def score_histograms(rows: np.ndarray):
    """(tp, fp) histograms over 1,000 confidence bins; score s goes to bin min(999, floor(1000 s))."""
    tp = np.zeros(N_BINS)
    fp = np.zeros(N_BINS)
    if len(rows):
        rows = np.asarray(rows, float).reshape(-1, 2)
        b = np.minimum(N_BINS - 1, np.floor(rows[:, 0] * N_BINS).astype(int)).clip(0)
        np.add.at(tp, b, rows[:, 1])
        np.add.at(fp, b, 1 - rows[:, 1])
    return tp, fp


def ap_from_histograms(tp: np.ndarray, fp: np.ndarray, n_gt: float) -> float:
    """Approximate AP from binned (tp, fp) counts, used inside the bootstrap. NaN when there is no reference box."""
    if n_gt <= 0:
        return float("nan")
    tp, fp = tp[::-1], fp[::-1]
    ctp, cfp = np.cumsum(tp), np.cumsum(fp)
    if ctp[-1] + cfp[-1] == 0:
        return 0.0
    keep = (tp + fp) > 0
    return _interpolated_ap(ctp[keep], cfp[keep], n_gt)
