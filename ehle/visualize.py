"""Draw reference labels (and optionally a run's predictions) on a clip's reviewed frames.

    python -m ehle.visualize --data DATA_ROOT --clip 0766e45a [--pred RUN_DIR] [--view left] --out clip.mp4
    python -m ehle.visualize ... --frame 50 --out frame.jpg          # one reviewed frame

Reference: wearer left = blue, wearer right = red, other person = yellow, not a hand = magenta, ignore region = grey;
predictions = green (side letter and score in the label). The scored area is outlined in white.
"""
from __future__ import annotations

import argparse
import json
import os

COLORS = {"L": (255, 128, 0), "R": (0, 0, 255), "O": (0, 220, 255), "X": (255, 0, 255), "IGN": (150, 150, 150)}


def _frames(video, wanted):
    import cv2
    out, cap, j = {}, cv2.VideoCapture(video), 0
    while wanted and j <= max(wanted):
        ok, f = cap.read()
        if not ok:
            break
        if j in wanted:
            out[j] = f
        j += 1
    cap.release()
    return out


def render(data, clip_id, view="left", pred_dir=None, frame=None):
    import cv2
    lab = json.load(open(os.path.join(data, "clips", clip_id, "labels.json")))
    reviewed = lab["reviewed_frames"]
    idx = [frame] if frame is not None else list(range(len(reviewed)))
    imgs = _frames(os.path.join(data, "clips", clip_id, f"{view}.mp4"), {reviewed[i] for i in idx})
    preds = None
    if pred_dir and os.path.exists(os.path.join(pred_dir, f"{clip_id}.json")):
        d = json.load(open(os.path.join(pred_dir, f"{clip_id}.json")))
        preds = {fr["frame"]: fr["hands"] for fr in (d.get(view) or [])}
    sf = lab["scoring_frame"]
    lo, top, hi, bot = sf["area"]
    area = [lo / sf["sx"] + sf["x0"], (top - sf["band"]) / sf["sy"] + sf["y0"], hi / sf["sx"] + sf["x0"], (bot - sf["band"]) / sf["sy"] + sf["y0"]]
    key = "box" if view == "left" else "box_right"
    out = []
    for i in idx:
        im = imgs.get(reviewed[i])
        if im is None:
            continue
        cv2.rectangle(im, (int(area[0]), int(area[1])), (int(area[2]), int(area[3])), (255, 255, 255), 1)
        for h in lab["hands"]:
            e = h["frames"][i]
            if not e or not e.get(key):
                continue
            b = [int(round(v)) for v in e[key]]
            col = COLORS["IGN"] if e.get("ignore") else COLORS[e["label"]]
            cv2.rectangle(im, (b[0], b[1]), (b[2], b[3]), col, 2)
            tag = e["label"] + (" ign" if e.get("ignore") else "") + (" part" if e.get("visibility") == "partly_hidden" else "")
            cv2.putText(im, tag, (b[0], max(12, b[1] - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, col, 1)
        for reg in lab.get("ignore_regions") or []:
            if reg["reviewed_index"] == i and reg.get(key):
                b = [int(round(v)) for v in reg[key]]
                cv2.rectangle(im, (b[0], b[1]), (b[2], b[3]), COLORS["IGN"], 1)
        for p in (preds or {}).get(reviewed[i], []):
            b = [int(round(v)) for v in p["box"]]
            cv2.rectangle(im, (b[0], b[1]), (b[2], b[3]), (0, 200, 0), 1)
            s = (p.get("side") or "?")[0].upper() + ("" if p.get("score") is None else f" {p['score']:.2f}")
            cv2.putText(im, s, (b[0], b[3] + 14), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 200, 0), 1)
        cv2.putText(im, f"{clip_id} {view} reviewed {i} (video frame {reviewed[i]})", (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        out.append(im)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--clip", required=True)
    ap.add_argument("--view", default="left", choices=["left", "right"])
    ap.add_argument("--pred", default=None)
    ap.add_argument("--frame", type=int, default=None, help="one reviewed frame index (0-100)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    import cv2
    ims = render(a.data, a.clip, a.view, a.pred, a.frame)
    if a.out.endswith((".jpg", ".png")):
        cv2.imwrite(a.out, ims[0])
    else:
        h, w = ims[0].shape[:2]
        vw = cv2.VideoWriter(a.out, cv2.VideoWriter_fourcc(*"mp4v"), 10, (w, h))
        for im in ims:
            vw.write(im)
        vw.release()
    print("written", a.out)


if __name__ == "__main__":
    main()
