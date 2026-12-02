"""Minimal example: run a per-frame hand detector on every clip and write a run folder.

    python examples/write_predictions.py --data data --out runs/my_detector

Replace ``detect`` with your model. It receives one RGB frame (H x W x 3, uint8) and returns hands as dicts with ``box``
([x1, y1, x2, y2] in that frame's pixels), ``score`` and ``side`` ("left" / "right" / None).
"""
import argparse
import json
import os

import cv2

from ehle.data import load_metadata


def detect(rgb):
    return []  # your model here


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--all-frames", action="store_true", help="process every frame instead of the reviewed frames only")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    json.dump({"name": "my_detector", "views": ["left"], "context": "single frame", "score_threshold": 0.5,
               "box_source": "detector box", "outputs": {"score": True, "side": True, "owner": "none"}},
              open(os.path.join(a.out, "system.json"), "w"), indent=1)
    for cid in sorted(load_metadata(a.data)):
        clip_dir = os.path.join(a.data, "clips", cid)
        wanted = None if a.all_frames else set(json.load(open(os.path.join(clip_dir, "labels.json")))["reviewed_frames"])
        cap, frames, k = cv2.VideoCapture(os.path.join(clip_dir, "left.mp4")), [], 0
        while True:
            ok, bgr = cap.read()
            if not ok:
                break
            if wanted is None or k in wanted:
                frames.append({"frame": k, "hands": detect(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))})
            k += 1
        cap.release()
        json.dump({"clip_id": cid, "left": frames, "right": None}, open(os.path.join(a.out, f"{cid}.json"), "w"))


if __name__ == "__main__":
    main()
