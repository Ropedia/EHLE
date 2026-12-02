"""Per-clip scoring and aggregation (docs/metrics.md defines every measure).

Each clip is scored per view into counters, AP rows, per-track observations, cross-view counts and keypoint errors.
Counters add across clips, so any group of clips (source, condition, session resample) is scored by summing.
"""
from __future__ import annotations

import collections
from dataclasses import dataclass, field

import numpy as np

from .data import SIZE_BINS
from .matching import average_precision, greedy_ap_rows, hungarian, iou_matrix, valid_and_cost

AP_KEYS = ("wearer", "all", "small", "partly_hidden")
PCK_THRESHOLDS = (0.05, 0.1, 0.15, 0.2)
KP_MIN_SIZE = 8.0          # floor (scoring-frame pixels) of the reference keypoint-box size used to normalise PCK
FALSE_IOU = 0.2            # distractor clips: an output with IoU below this to every labelled hand is a false detection


@dataclass
class ClipResult:
    clip_id: str
    view: str
    missing: bool = False
    counts: collections.Counter = field(default_factory=collections.Counter)
    ap_rows: dict = field(default_factory=dict)
    tracks: dict = field(default_factory=dict)        # track id -> [(frame, ref side, matched, pred side, pred track)]
    kp_errors: list = field(default_factory=list)     # per reference hand-frame: (reference-joint mask, 21 normalised errors
                                                      # (NaN = miss / no joint), kp_status)


def _in_window(i, window):
    return bool(window) and window[0] <= i <= window[1]


def _op_dets(hands, system, scoring):
    """[(score, box, hand)] mapped to the scoring frame; and the subset at the operating point."""
    out = []
    for h in hands:
        b = scoring.box(h["box"], clip_to_area=True)
        if b is None:
            continue
        out.append((1.0 if h["score"] is None else h["score"], b, h))
    thr = system.get("score_threshold")
    has_score = system["outputs"]["score"]
    op = [x for x in out if thr is None or not has_score or x[0] >= thr]
    return out, op


def score_clip_view(clip, preds, view: str, system: dict, criterion: str = "iou50", window=None) -> ClipResult:
    """Score one clip in one view. ``preds`` is the output of ``predictions.load_clip_predictions`` (or None).

    ``window`` = (first, last) reviewed-frame index, inclusive: only those reviewed frames are scored (matching is per frame,
    so it is unchanged; tracks, dropouts and flips are those inside the window). None scores all reviewed frames."""
    res = ClipResult(clip.clip_id, view)
    frames = None if preds is None else preds.get(view)
    res.missing = frames is None
    has_score = system["outputs"]["score"]
    owner_mode = system["outputs"]["owner"]
    C = res.counts
    ap = {k: [] for k in AP_KEYS}
    tracks = collections.defaultdict(list)
    no_hands_window = clip.meta.get("no_hands_window")
    distractor_clip = "distractor" in clip.conditions
    for i, vf in enumerate(clip.reviewed_frames):
        if window is not None and not (window[0] <= i <= window[1]):
            continue
        R = clip.refs[view][i]
        if frames is None or vf not in frames:
            C["frames_missing"] += 1
            hands = []
        else:
            hands = frames[vf]
        dets_all, op = _op_dets(hands, system, clip.scoring)
        W = [g for g in R if g.role == "W"]
        O = [g for g in R if g.role == "O"]
        IG = [g for g in R if g.role == "IGN"]
        X = [g for g in R if g.role == "X"]       # not a hand: neither a target nor an ignore region
        WO = W + O
        bx = lambda gs: [g.box for g in gs]  # noqa: E731

        # ---- AP: every retained detection, greedy matching in score order
        if has_score:
            dl = [(s, b) for s, b, _ in dets_all]
            ap["wearer"] += greedy_ap_rows(dl, bx(W), bx(IG + O), criterion)
            ap["all"] += greedy_ap_rows(dl, bx(WO), bx(IG), criterion)
            for key, pick in (("small", lambda g: g.small), ("partly_hidden", lambda g: g.visibility == "partly_hidden")):
                sub = [g for g in W if pick(g)]
                if sub:
                    ap[key] += greedy_ap_rows(dl, bx(sub), bx(IG + O) + [g.box for g in W if not pick(g)], criterion)

        # ---- operating point: one-to-one Hungarian matching to wearer + other-person boxes
        D = [b for _, b, _ in op]
        C["frames"] += 1
        C["dets"] += len(D)
        C["W"] += len(W)
        C["O"] += len(O)
        C["IGN"] += len(IG)
        C["X"] += len(X)
        if X and D:
            C["X_hit"] += int((iou_matrix(D, bx(X)) >= 0.5).any(0).sum())
        m = hungarian(D, bx(WO), criterion)
        inv = {j: k for k, j in m.items()}
        vi = valid_and_cost(criterion, D, bx(IG))[0] if (IG and D) else None
        fp = [k for k in range(len(D)) if k not in m and not (vi is not None and vi[k].any())]
        C["tp"] += len(m)
        C["fp"] += len(fp)
        for j, g in enumerate(WO):
            hit = j in inv
            if g.role == "W":
                C["W_matched"] += hit
                if g.small:
                    C["small"] += 1
                    C["small_matched"] += hit
                if g.visibility == "partly_hidden":
                    C["partly_hidden"] += 1
                    C["partly_hidden_matched"] += hit
                if g.size_bin is not None:
                    C[f"size{g.size_bin}"] += 1
                    C[f"size{g.size_bin}_matched"] += hit
            else:
                C["O_matched"] += hit

        # ---- side and owner on matched hands
        for k, j in m.items():
            g = WO[j]
            h = op[k][2]
            if g.role == "W" and h["side"] in ("L", "R"):
                C["side_n"] += 1
                C["side_ok"] += int(h["side"] == g.side)
            if owner_mode == "probability" and h["p_other"] is not None:
                says_other = h["p_other"] >= 0.5
                C["owner_n"] += 1
                if g.role == "W":
                    C["owner_ok"] += int(not says_other)
                else:
                    C["owner_ok"] += int(says_other)
                    C["O_claimed_wearer"] += int(not says_other)

        # ---- extra outputs
        if len(W) == 1:
            C["one_wearer_frames"] += 1
            C["one_wearer_frames_unmatched"] += int(bool(fp))
        if not W and not O and not IG:
            C["empty_frames"] += 1
            C["empty_fp"] += len(D)
        if _in_window(i, no_hands_window):
            C["no_hands_frames"] += 1
            C["no_hands_fp"] += len(fp)
        if distractor_clip:
            iou_wo = iou_matrix(D, bx(WO))
            iou_ig = iou_matrix(D, bx(IG))
            C["distractor_frames"] += 1
            C["distractor_false"] += sum(
                1 for k in range(len(D))
                if (iou_wo.shape[1] == 0 or iou_wo[k].max() < FALSE_IOU) and (iou_ig.shape[1] == 0 or iou_ig[k].max() < 0.5))

        # ---- continuity: wearer tracks
        for j, g in enumerate(W):
            k = inv.get(j)
            h = op[k][2] if k is not None else None
            tracks[g.track].append((i, g.side, k is not None, h["side"] if h else None, h["track_id"] if h else None))

        # ---- 2D keypoints (left view; same side when the system gives one; box IoU >= 0.3; best IoU)
        for g in W:
            if g.kp2d is None:
                continue
            ref = np.asarray(g.kp2d, float)
            ok = np.isfinite(ref).all(1)
            if not ok.any():
                continue
            size = max(KP_MIN_SIZE, float(np.ptp(ref[ok], axis=0).max()))
            best, best_iou = None, 0.3
            for s, b, h in op:
                if h["side"] in ("L", "R") and h["side"] != g.side:
                    continue
                v = float(iou_matrix([b], [g.box])[0, 0])
                if v >= best_iou:
                    best, best_iou = h, v
            err = np.full(21, np.nan)
            if best is not None and best.get("kp2d"):
                pk = np.asarray([clip.scoring.point(p[0], p[1]) for p in best["kp2d"][:21]], float)
                if len(pk) == 21:
                    err = np.linalg.norm(pk - ref, axis=1) / size
            err[~ok] = np.nan
            res.kp_errors.append((ok, err, g.kp_status))
            # keypoint recall: every reference joint counts, joints of missed hands fail
            C["kp_hands"] += 1
            C["kp_joints"] += int(ok.sum())
            for t in PCK_THRESHOLDS:
                C[f"kp_within@{t}"] += int((err[ok] <= t).sum())

    res.ap_rows = {k: np.asarray(v, np.float32).reshape(-1, 2) for k, v in ap.items()}
    res.tracks = dict(tracks)
    _track_counts(res)
    return res


def _track_counts(res: ClipResult):
    C = res.counts
    for rows in res.tracks.values():
        rows.sort()
        C["tracks"] += 1
        C["track_frames"] += len(rows)
        matched = [r for r in rows if r[2]]
        C["track_matched_frames"] += len(matched)
        for a, b in zip(matched, matched[1:]):
            if a[1] == b[1] and a[3] in ("L", "R") and b[3] in ("L", "R"):
                C["flip_pairs"] += 1
                C["flips"] += int(a[3] != b[3])
            if a[4] is not None and b[4] is not None:
                C["id_pairs"] += 1
                C["id_switches"] += int(a[4] != b[4])
        flags = [r[2] for r in rows]
        if not any(flags):
            C["tracks_never_matched"] += 1
            C["never_matched_frames"] += len(flags)
            continue
        f0 = flags.index(True)
        f1 = len(flags) - 1 - flags[::-1].index(True)
        C["tracks_seen"] += 1
        C["lead_frames"] += f0
        C["trail_frames"] += len(flags) - 1 - f1
        run = 0
        for f in flags[f0:f1 + 1]:
            if not f:
                run += 1
            elif run:
                C["dropouts"] += 1
                C["dropout_frames"] += run
                run = 0


def cross_view_counts(clip, preds, system: dict, criterion: str = "iou50") -> collections.Counter:
    """Wearer hands matched in both views of the same frame: side agreement and both-correct counts."""
    C = collections.Counter()
    if not preds or "left" not in preds or "right" not in preds or not system["outputs"]["side"]:
        return C
    for i, vf in enumerate(clip.reviewed_frames):
        sides = collections.defaultdict(dict)
        for view in ("left", "right"):
            G = [g for g in clip.refs[view][i] if g.role == "W"]
            _, op = _op_dets(preds[view].get(vf, []), system, clip.scoring)
            if not G or not op:
                continue
            for k, j in hungarian([b for _, b, _ in op], [g.box for g in G], criterion).items():
                sides[(G[j].track, G[j].side)][view] = op[k][2]["side"]
        for (_, ref_side), sd in sides.items():
            if sd.get("left") in ("L", "R") and sd.get("right") in ("L", "R"):
                C["xview_n"] += 1
                C["xview_agree"] += int(sd["left"] == sd["right"])
                C["xview_both_correct"] += int(sd["left"] == ref_side and sd["right"] == ref_side)
    return C


def _div(a, b):
    return a / b if b else None


def summarize(results: list, system: dict) -> dict:
    """Metrics for a group of ClipResults (one view)."""
    C = collections.Counter()
    for r in results:
        C.update(r.counts)
    has_score = system["outputs"]["score"]
    owner_mode = system["outputs"]["owner"]
    out = {
        "clips": len(results),
        "clips_missing": sum(r.missing for r in results),
        "frames": C["frames"],
        "frames_missing": C["frames_missing"],
        "wearer_boxes": C["W"],
        "other_boxes": C["O"],
        # detection
        "wearer_recall": _div(C["W_matched"], C["W"]),
        "all_hand_recall": _div(C["W_matched"] + C["O_matched"], C["W"] + C["O"]),
        "precision": _div(C["tp"], C["tp"] + C["fp"]),
        "partly_hidden_recall": _div(C["partly_hidden_matched"], C["partly_hidden"]),
        "small_recall": _div(C["small_matched"], C["small"]),
        "small_boxes": C["small"],
        # extra outputs
        "unmatched_per_100_frames": _div(100 * C["fp"], C["frames"]),
        "fp_per_image_empty": _div(C["empty_fp"], C["empty_frames"]),
        "empty_frames": C["empty_frames"],
        "fp_per_image_no_hands_window": _div(C["no_hands_fp"], C["no_hands_frames"]),
        "no_hands_frames": C["no_hands_frames"],
        "unmatched_output_rate": _div(C["one_wearer_frames_unmatched"], C["one_wearer_frames"]),
        "one_wearer_frames": C["one_wearer_frames"],
        "distractor_false_per_image": _div(C["distractor_false"], C["distractor_frames"]),
        "not_a_hand_boxes": C["X"],
        "not_a_hand_hit_rate": _div(C["X_hit"], C["X"]),
        # side and owner
        "side_accuracy": _div(C["side_ok"], C["side_n"]) if system["outputs"]["side"] else None,
        "side_output_coverage": _div(C["side_n"], C["W_matched"]) if system["outputs"]["side"] else None,
        "others_output_share": _div(C["O_matched"], C["O"]),
    }
    if out["side_accuracy"] is not None:
        out["side_error"] = 1.0 - out["side_accuracy"]
    if owner_mode == "probability":
        out["owner_accuracy"] = _div(C["owner_ok"], C["owner_n"])
        out["others_as_wearer"] = _div(C["O_claimed_wearer"], C["O"])
    elif owner_mode == "wearer_only":
        out["owner_accuracy"] = _div(C["W_matched"], C["W_matched"] + C["O_matched"])
        out["others_as_wearer"] = _div(C["O_matched"], C["O"])
    else:
        out["owner_accuracy"] = None
        out["others_as_wearer"] = None
    # continuity
    out.update({
        "side_flips_per_100": _div(100 * C["flips"], C["flip_pairs"]) if system["outputs"]["side"] else None,
        "flip_pairs": C["flip_pairs"],
        "dropouts_per_track": _div(C["dropouts"], C["tracks_seen"]),
        "never_matched_track_share": _div(C["tracks_never_matched"], C["tracks"]),
        # where missed track frames lie (shares of all track frames; with wearer recall they sum to 1)
        "never_matched_frame_share": _div(C["never_matched_frames"], C["track_frames"]),
        "lead_in_share": _div(C["lead_frames"], C["track_frames"]),
        "trailing_share": _div(C["trail_frames"], C["track_frames"]),
        "internal_gap_share": _div(C["dropout_frames"], C["track_frames"]),
        "tracks": C["tracks"],
        "id_switches_per_100": _div(100 * C["id_switches"], C["id_pairs"]) if system["outputs"]["track_id"] else None,
        "id_pairs": C["id_pairs"],
    })
    # cross-view
    if C["xview_n"]:
        out["cross_view_side_agreement"] = _div(C["xview_agree"], C["xview_n"])
        out["cross_view_both_correct"] = _div(C["xview_both_correct"], C["xview_n"])
        out["cross_view_hands"] = C["xview_n"]
    # AP
    if has_score:
        for key, n_gt in (("wearer", C["W"]), ("all", C["W"] + C["O"]), ("small", C["small"]), ("partly_hidden", C["partly_hidden"])):
            rows = [r.ap_rows[key] for r in results if len(r.ap_rows.get(key, ()))]
            arr = np.concatenate(rows) if rows else np.zeros((0, 2), np.float32)
            out[f"{key}_ap50" if key != "all" else "all_hand_ap50"] = average_precision(arr, n_gt)
    # recall by box size (visible wearer boxes inside the scored area)
    out["size_recall"] = {lab: _div(C[f"size{k}_matched"], C[f"size{k}"]) for k, lab in enumerate(SIZE_BINS)}
    out["size_boxes"] = {lab: C[f"size{k}"] for k, lab in enumerate(SIZE_BINS)}
    # keypoints
    errs = [e for r in results for e in r.kp_errors]
    if errs and system["outputs"].get("kp2d"):
        out["kp_reference_hands"] = len(errs)
        out["kp_coverage"] = sum(bool(np.isfinite(e[ok]).any()) for ok, e, _ in errs) / len(errs)
        for t in PCK_THRESHOLDS:
            out[f"kp_recall@{t}"] = _div(C[f"kp_within@{t}"], C["kp_joints"])
        for suffix, keep in (("", None), ("_corrected", "corrected")):
            E = [e[ok] for ok, e, st in errs if (keep is None or st == keep) and np.isfinite(e[ok]).any()]
            E = np.concatenate(E) if E else np.zeros(0)
            E = E[np.isfinite(E)]
            for t in PCK_THRESHOLDS:
                out[f"pck{suffix}@{t}"] = float((E <= t).mean()) if len(E) else None
    return out
