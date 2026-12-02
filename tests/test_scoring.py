"""Scorer tests on a synthetic two-clip benchmark (no data download needed).  python -m pytest tests"""
import json
import os

import numpy as np
import pytest

from ehle.evaluate import evaluate
from ehle.matching import average_precision, greedy_ap_rows, hungarian, iou_matrix


def test_iou_and_hungarian():
    a = [0, 0, 10, 10]
    b = [5, 0, 15, 10]
    assert iou_matrix([a], [b])[0, 0] == pytest.approx(50 / 150)
    # the detection with the better overlap wins the one reference box
    m = hungarian([[0, 0, 10, 10], [1, 0, 11, 10]], [[0, 0, 10, 10]])
    assert m == {0: 0}
    assert hungarian([[0, 0, 10, 10]], [[20, 20, 30, 30]]) == {}


def test_ap_perfect_and_ignore():
    rows = greedy_ap_rows([(0.9, [0, 0, 10, 10]), (0.8, [50, 50, 60, 60])], [[0, 0, 10, 10]], [[50, 50, 60, 60]])
    assert rows == [(0.9, 1)]  # second detection lies on an ignore region
    assert average_precision(np.array(rows), 1) == pytest.approx(1.0)
    assert average_precision(np.zeros((0, 2)), 3) == 0.0
    assert average_precision(np.zeros((0, 2)), 0) is None


def test_ap_tie_invariance():
    # three tied detections (2 TP, 1 FP) and one lower-score TP: AP must not depend on the order of the tied rows
    a = np.array([(1.0, 1), (1.0, 1), (1.0, 0), (0.5, 1)])
    b = np.array([(1.0, 0), (1.0, 1), (1.0, 1), (0.5, 1)])
    assert average_precision(a, 4) == pytest.approx(average_precision(b, 4))
    # PR points per distinct score: (0.5, 2/3) then (0.75, 0.75); the interpolated envelope is 0.75 up to recall 0.75
    assert average_precision(b, 4) == pytest.approx(76 * 0.75 / 101)


def _write(root, run):
    os.makedirs(f"{root}/metadata")
    metas = []
    for cid, src, sess, conds in (("aaaa0001", "xperience10m", "s1", ["crossing"]), ("bbbb0002", "ropedia", "s2", ["distractor"])):
        metas.append({"clip_id": cid, "source": src, "width": 512, "height": 512, "fps": 20, "n_frames": 3, "session": sess,
                      "conditions": conds, "sublabels": [], "sampled_condition": conds[0], "reference_set": None,
                      "event_window": [0, 2], "no_hands_window": None})
        os.makedirs(f"{root}/clips/{cid}")
        L = {"label": "L", "box": [100, 100, 150, 150], "box_right": None, "visibility": "visible", "ignore": False}
        R = {"label": "R", "box": [300, 100, 350, 150], "box_right": None, "visibility": "partly_hidden", "ignore": False}
        O = {"label": "O", "box": [400, 300, 440, 340], "box_right": None, "visibility": "visible", "ignore": False}
        lab = {"clip_id": cid, "format_version": 1,
               "scoring_frame": {"x0": 0, "y0": 0, "sx": 1, "sy": 1, "band": 0, "area": [0, 0, 512, 512]},
               "reviewed_frames": [0, 1, 2],
               "hands": [{"track": 0, "frames": [L, L, L]}, {"track": 1, "frames": [R, R, None]}, {"track": 2, "frames": [O, None, None]}]}
        json.dump(lab, open(f"{root}/clips/{cid}/labels.json", "w"))
    with open(f"{root}/metadata/clips.jsonl", "w") as f:
        for m in metas:
            f.write(json.dumps(m) + "\n")
    os.makedirs(run)
    json.dump({"name": "toy", "score_threshold": 0.5, "outputs": {"score": True, "side": True, "owner": "none"}},
              open(f"{run}/system.json", "w"))
    # clip 1: finds L on all frames (side flips once on frame 2), R on frame 0 only, one low-score false positive
    p1 = {"clip_id": "aaaa0001", "left": [
        {"frame": 0, "hands": [{"box": [101, 100, 150, 151], "score": 0.9, "side": "left"},
                               {"box": [300, 100, 350, 150], "score": 0.8, "side": "right"},
                               {"box": [10, 10, 40, 40], "score": 0.3, "side": "left"}]},
        {"frame": 1, "hands": [{"box": [100, 100, 150, 150], "score": 0.9, "side": "left"}]},
        {"frame": 2, "hands": [{"box": [100, 100, 150, 150], "score": 0.9, "side": "right"}]}]}
    json.dump(p1, open(f"{run}/aaaa0001.json", "w"))
    # clip 2: no file -> scored as no detections


def test_end_to_end(tmp_path):
    root, run = str(tmp_path / "data"), str(tmp_path / "run")
    _write(root, run)
    rep = evaluate(root, run, ("left",), n_boot=50, workers=1)
    g = rep["views"]["left"]["groups"]
    a = g["all"]
    # wearer boxes: per clip L x3 + R x2 = 5, two clips -> 10; matched: L x3 + R x1 = 4
    assert a["wearer_boxes"] == 10
    assert a["wearer_recall"] == pytest.approx(0.4)
    assert a["precision"] == pytest.approx(1.0)            # the 0.3 box is below the operating point
    assert a["side_accuracy"] == pytest.approx(3 / 4)       # frame 2 says right for the left hand
    assert a["side_flips_per_100"] == pytest.approx(50.0)   # L track: pairs (0,1) same, (1,2) flipped
    assert a["partly_hidden_recall"] == pytest.approx(1 / 4)
    assert a["clips_missing"] == 1
    assert rep["views"]["left"]["missing_clips"] == ["bbbb0002"]
    assert g["condition=crossing"]["wearer_recall"] == pytest.approx(0.8)
    assert g["condition=distractor"]["wearer_recall"] == 0.0
    assert a["owner_accuracy"] is None
    assert 0.0 < a["wearer_ap50"] <= 1.0


def test_event_window_tracks_and_size(tmp_path):
    root, run = str(tmp_path / "data"), str(tmp_path / "run")
    _write(root, run)
    metas = [json.loads(x) for x in open(f"{root}/metadata/clips.jsonl")]
    for m in metas:
        m["event_window"] = [1, 2]
    with open(f"{root}/metadata/clips.jsonl", "w") as f:
        f.write("".join(json.dumps(m) + "\n" for m in metas))
    whole = evaluate(root, run, ("left",), n_boot=0, workers=1)["views"]["left"]["groups"]
    ev = evaluate(root, run, ("left",), n_boot=0, workers=1, window="event",
                  extra_groups={"xp": ["aaaa0001"]})["views"]["left"]["groups"]
    # frames 1-2 of clip 1: L x2 (matched) + R x1 (missed); clip 2: L x2 + R x1, no file
    assert ev["all"]["frames"] == 4 and ev["all"]["wearer_boxes"] == 6
    assert ev["xp"]["wearer_recall"] == pytest.approx(2 / 3)
    assert ev["xp"]["side_flips_per_100"] == pytest.approx(100.0)   # inside the window the L track has one pair, flipped
    # whole clip 1: R track matched on frame 0, missed on frame 1 -> trailing; clip 2: both tracks never matched
    a = whole["all"]
    assert a["never_matched_frame_share"] == pytest.approx(5 / 10)
    assert a["trailing_share"] == pytest.approx(1 / 10)
    assert a["lead_in_share"] == 0.0 and a["internal_gap_share"] == 0.0
    assert a["wearer_recall"] + a["never_matched_frame_share"] + a["trailing_share"] == pytest.approx(1.0)
    assert a["unmatched_per_100_frames"] == 0.0
    # 50-px boxes in a 512-px scored area: short side 9.8 % -> bin 8-12; R boxes are partly hidden (no size bin)
    assert a["size_boxes"]["8-12"] == 6 and a["size_recall"]["8-12"] == pytest.approx(0.5)


def test_keypoint_recall(tmp_path):
    root, run = str(tmp_path / "data"), str(tmp_path / "run")
    _write(root, run)
    kp = [[100 + 2 * j, 100 + 2 * j] for j in range(21)]          # keypoint box 40 px -> PCK@0.1 radius 4 px
    lab = json.load(open(f"{root}/clips/aaaa0001/labels.json"))
    for e in lab["hands"][0]["frames"]:
        e.update(kp2d=kp, kp_status="corrected")
    json.dump(lab, open(f"{root}/clips/aaaa0001/labels.json", "w"))
    sysd = json.load(open(f"{run}/system.json"))
    sysd["outputs"]["kp2d"] = True
    json.dump(sysd, open(f"{run}/system.json", "w"))
    p = json.load(open(f"{run}/aaaa0001.json"))
    p["left"][0]["hands"][0]["kp2d"] = [[x + 3, y] for x, y in kp]   # 3 px off: within 0.1 x 40
    p["left"][1]["hands"][0]["kp2d"] = [[x + 6, y] for x, y in kp]   # 6 px off: outside 0.1, inside 0.2
    json.dump(p, open(f"{run}/aaaa0001.json", "w"))                 # frame 2: right side -> not matched to the left hand
    a = evaluate(root, run, ("left",), n_boot=0, workers=1)["views"]["left"]["groups"]["all"]
    assert a["kp_reference_hands"] == 3
    assert a["kp_coverage"] == pytest.approx(2 / 3)
    assert a["pck@0.1"] == pytest.approx(0.5) and a["pck@0.2"] == pytest.approx(1.0)
    assert a["kp_recall@0.1"] == pytest.approx(1 / 3) and a["kp_recall@0.2"] == pytest.approx(2 / 3)
    assert a["pck_corrected@0.1"] == pytest.approx(0.5)
