"""Load benchmark clips and reference labels.

Local layout (``python -m ehle.download`` creates it)::

    <root>/metadata/clips.jsonl          one JSON object per clip
    <root>/clips/<clip_id>/labels.json   reference labels
    <root>/clips/<clip_id>/calib.json    rectified pinhole intrinsics and stereo baseline
    <root>/clips/<clip_id>/{left,right}.mp4, frames.csv

All label and prediction boxes are ``[x1, y1, x2, y2]`` in pixels of the released (native) frame. Scoring happens in the
clip's *scoring frame*: the 512-pixel-wide image that reviewers labelled (see ``ScoringFrame``).
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

import numpy as np

SOURCES = ("xperience10m", "ropedia")
LABELS = ("L", "R", "O", "X")
VISIBILITY = ("visible", "partly_hidden", "fully_hidden")
MIN_BOX_PX = 3.0          # boxes narrower or lower than this in the scoring frame are discarded
REVIEW_WIDTH = 512.0      # width of the scoring frame (used by the small-hand bin)


@dataclass(frozen=True)
class ScoringFrame:
    """Affine map from native pixels to the scoring frame, and the scored area.

    ``X = (x - x0) * sx`` and ``Y = (y - y0) * sy + band``. The scored area is ``area = [x_lo, y_lo, x_hi, y_hi]`` in the
    scoring frame. For Xperience-10M clips the map is the identity and the area is the whole 512 x 512 frame; for Ropedia
    recordings it is the central region shown to reviewers.
    """
    x0: float = 0.0
    y0: float = 0.0
    sx: float = 1.0
    sy: float = 1.0
    band: float = 0.0
    area: tuple = (0.0, 0.0, 512.0, 512.0)

    def box(self, b, clip_to_area: bool = False):
        """Native box -> scoring-frame box. With ``clip_to_area`` the box is clipped to the scored area and None is
        returned when it is less than 3 px wide or high afterwards."""
        x1 = (b[0] - self.x0) * self.sx
        x2 = (b[2] - self.x0) * self.sx
        y1 = (b[1] - self.y0) * self.sy + self.band
        y2 = (b[3] - self.y0) * self.sy + self.band
        if clip_to_area:
            lo, top, hi, bot = self.area
            x1, x2 = min(max(x1, lo), hi), min(max(x2, lo), hi)
            y1, y2 = min(max(y1, top), bot), min(max(y2, top), bot)
            if x2 - x1 < MIN_BOX_PX or y2 - y1 < MIN_BOX_PX:
                return None
        return [x1, y1, x2, y2]

    def point(self, x, y):
        return (x - self.x0) * self.sx, (y - self.y0) * self.sy + self.band


@dataclass
class RefBox:
    """One reference box on one reviewed frame and view, in the scoring frame."""
    box: list
    role: str              # "W" wearer hand, "O" other person's hand, "X" not a hand, "IGN" ignore region
    side: str | None       # "L" / "R" for wearer hands
    track: int
    visibility: str = "visible"
    small: bool = False    # in the small-hand size bin (Xperience-10M only)
    kp2d: list | None = None
    kp_status: str | None = None   # "corrected" / "confirmed" / "unchecked" for left-view keypoints
    size_bin: int | None = None    # index into SIZE_BINS (visible wearer boxes inside the scored area only)


@dataclass
class Clip:
    clip_id: str
    meta: dict
    reviewed_frames: list            # video frame index of each reviewed frame (101)
    scoring: ScoringFrame
    refs: dict = field(default_factory=dict)   # view -> list (per reviewed frame) of RefBox

    @property
    def source(self) -> str:
        return self.meta["source"]

    @property
    def session(self) -> str:
        return self.meta["session"]

    @property
    def conditions(self) -> list:
        return self.meta.get("conditions") or []

    @property
    def sublabels(self) -> list:
        return self.meta.get("sublabels") or []


def load_metadata(root: str) -> dict:
    """{clip_id: metadata} from ``metadata/clips.jsonl``."""
    path = os.path.join(root, "metadata", "clips.jsonl")
    out = {}
    with open(path) as f:
        for line in f:
            if line.strip():
                m = json.loads(line)
                out[m["clip_id"]] = m
    return out


def _role(entry) -> str:
    if entry.get("ignore"):
        return "IGN"
    return {"L": "W", "R": "W", "O": "O", "X": "X"}.get(entry["label"], "IGN")


def _is_small(box, role, visibility, source) -> bool:
    """Small-hand bin (Xperience-10M wearer boxes only): visible box with short side 4.5-8 % of the frame height and at
    least 2 % of the frame inside every border."""
    if source != "xperience10m" or role != "W" or visibility != "visible":
        return False
    short = min(box[2] - box[0], box[3] - box[1])
    m = 0.02 * REVIEW_WIDTH
    return (0.045 * REVIEW_WIDTH <= short <= 0.08 * REVIEW_WIDTH and box[0] >= m and box[1] >= m
            and box[2] <= REVIEW_WIDTH - m and box[3] <= REVIEW_WIDTH - m)


SIZE_BINS = ("<4.5", "4.5-8", "8-12", "12-16", "16-24", ">=24")   # short side, % of the scored-area height


def _size_bin(box, role, visibility, area):
    """Size bin of a visible wearer box that lies at least 2 % of the scored-area height inside every border of the scored
    area: short side as a fraction of that height, bins [0, 4.5), [4.5, 8], (8, 12), [12, 16), [16, 24), [24, inf) %."""
    if role != "W" or visibility != "visible":
        return None
    lo, top, hi, bot = area
    h = bot - top
    if h <= 0 or min(box[0] - lo, box[1] - top, hi - box[2], bot - box[3]) < 0.02 * h:
        return None
    # Reference boxes lie on the reviewers' 0.1-px grid of the scoring frame (up to the rounding of released native
    # coordinates), and on some clip geometries a bin edge falls exactly on that grid. The short side is taken on the grid in
    # single precision, as in the paper's tables, so a box on an edge is binned the same way.
    f = float(np.float32(round(min(box[2] - box[0], box[3] - box[1]), 1))) / h
    if f < 0.045:
        return 0
    if f <= 0.08:
        return 1
    if f < 0.12:
        return 2
    return 3 if f < 0.16 else 4 if f < 0.24 else 5


KP_REFERENCES = {"reviewed": ("corrected", "confirmed"), "corrected": ("corrected",), "all": ("corrected", "confirmed", "unchecked")}


def load_clip(root: str, meta: dict, kp_reference: str = "reviewed") -> Clip:
    """Read one clip's labels into per-view, per-reviewed-frame lists of reference boxes (scoring frame).

    ``kp_reference`` picks the keypoints used as PCK reference by ``kp_status``: ``reviewed`` (corrected or confirmed by a
    reviewer, clips with final keypoints only; the default), ``corrected``, or ``all``."""
    kp_ok = KP_REFERENCES[kp_reference]
    kp_clip = kp_reference == "all" or meta.get("keypoints_final", True)
    cid = meta["clip_id"]
    with open(os.path.join(root, "clips", cid, "labels.json")) as f:
        lab = json.load(f)
    sf = lab["scoring_frame"]
    scoring = ScoringFrame(sf["x0"], sf["y0"], sf["sx"], sf["sy"], sf["band"], tuple(sf["area"]))
    n = len(lab["reviewed_frames"])
    refs = {"left": [[] for _ in range(n)], "right": [[] for _ in range(n)]}
    for hand in lab["hands"]:
        for i, e in enumerate(hand["frames"]):
            if not e:
                continue
            role = _role(e)
            vis = e.get("visibility") or "visible"
            for view, key in (("left", "box"), ("right", "box_right")):
                b = e.get(key)
                if not b or b[2] <= b[0] or b[3] <= b[1]:
                    continue
                sb = scoring.box(b)
                kp = None
                if view == "left" and e.get("kp2d") and kp_clip and e.get("kp_status", "confirmed") in kp_ok:
                    kp = [list(scoring.point(x, y)) for x, y in e["kp2d"]]
                elif view == "right" and e.get("kp2d_right"):
                    kp = [list(scoring.point(x, y)) for x, y in e["kp2d_right"]]
                refs[view][i].append(RefBox(
                    box=sb, role=role, side=e["label"] if e["label"] in ("L", "R") else None, track=hand["track"],
                    visibility=vis, small=_is_small(sb, role, vis, meta["source"]), kp2d=kp,
                    kp_status=e.get("kp_status") if view == "left" and kp is not None else None,
                    size_bin=_size_bin(sb, role, vis, scoring.area)))
    for reg in lab.get("ignore_regions") or []:
        for view, key in (("left", "box"), ("right", "box_right")):
            b = reg.get(key)
            if b and b[2] > b[0] and b[3] > b[1]:
                refs[view][reg["reviewed_index"]].append(RefBox(box=scoring.box(b), role="IGN", side=None, track=-1))
    return Clip(clip_id=cid, meta=meta, reviewed_frames=list(lab["reviewed_frames"]), scoring=scoring, refs=refs)


def iter_clips(root: str, clip_ids=None, kp_reference: str = "reviewed"):
    meta = load_metadata(root)
    for cid in sorted(clip_ids if clip_ids is not None else meta):
        yield load_clip(root, meta[cid], kp_reference)
