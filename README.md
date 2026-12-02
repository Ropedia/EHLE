<div align="center">

<h1>Ego Hands' Last Exam (EHLE)</h1>

<strong>Ropedia Algorithm Team</strong><br>
<a href="https://ropedia.github.io/EHLE"><img src="https://img.shields.io/badge/Project_Page-EHLE-2ea44f" alt="Project Page"></a>
<a href="./demo.mp4"><img src="https://img.shields.io/badge/Video-MP4-e53935?logo=youtube&amp;logoColor=white" alt="Demo video"></a>
<a href="https://huggingface.co/datasets/ropedia-ai/EHLE"><img src="https://img.shields.io/badge/%F0%9F%A4%97%20Hugging_Face-Dataset-yellow" alt="EHLE dataset on Hugging Face"></a>
<a href="https://huggingface.co/datasets/ropedia-ai/EHLE/tree/main/baselines"><img src="https://img.shields.io/badge/%F0%9F%A4%97%20Hugging_Face-Baselines-yellow" alt="Baseline predictions on Hugging Face"></a>

---

</div>

<div align="center">
  <img src="assets/teaser.png" alt="EHLE overview: 3,600 stereo clips across 13 hard conditions, with full-pipeline recall, the three-round review and the 600-clip blind study" width="100%"/>
</div>

https://github.com/user-attachments/assets/2bd5836e-fd38-4c5d-9cae-5cd8f39e0a96

## 🔍 Overview

**EHLE** is a stress test for complete egocentric hand-annotation systems. Hand boxes, sides and poses are now produced
automatically for large egocentric video datasets, but two common evaluation habits hide where these systems fail: averages
over whole recordings are dominated by easy frames, and evaluations that hand the system a ground-truth hand box skip detection
altogether. EHLE does neither.

- **Hard moments, not whole recordings.** 3,600 five-second stereo clips, each centred on one of **13 hard conditions**:
  no hands, a single wearer hand, bystanders, hand-like look-alikes, crossing hands, hand-hand overlap, object occlusion,
  hands cut by or entering the frame, small hands, gloves, low image quality, walking, and fast head motion or blur.
  Clean and randomly sampled clips serve as reference sets.
- **Full frame, no reference boxes.** Systems receive the whole image and the camera calibration, exactly as they would on
  unlabelled footage, and must find the hands themselves.
- **The right hands, not just hands.** Detection, ownership (the camera wearer's hands versus other people's), left/right
  side and continuity over time and across the two views are scored together, so a system cannot score well by finding
  every hand-shaped region.
- **Human-reviewed labels.** Every hand on 101 frames per clip is boxed and labelled in both views by reviewers who checked
  and corrected model proposals, with disputed left-view labels adjudicated; wearer hands also carry reviewer-checked 2D
  keypoints.
- **Session-level uncertainty.** 95 % intervals resample recording sessions, the unit within which clips are correlated.

| | |
|---|---|
| Clips | 3,600 five-second clips (5.0 hours), 1,078 recording sessions, native rectified stereo |
| Sources | Xperience-10M (1,507 clips, 512 x 512, 20 fps) and Ropedia recordings (2,093 clips, 30 fps, 1920 x 1088 plus 68 industrial-rig clips at 1920 x 1200 or 1600 x 1300) |
| Labels per reviewed frame | wearer left / right hand, other people's hands, not-a-hand look-alikes (on look-alike clips), ignore regions; visibility and track id, in both views; 2D keypoints of wearer hands |
| Hard conditions | 13, in three groups: presence and ownership, interaction and visibility, appearance and motion ([details](#-hard-conditions)) |
| Reference sets | clean (131 clips), random (91 clips) |
| Baselines | predictions of 7 full pipelines and 7 detectors on every clip ([details](#-baselines)) |

## 📦 Release

- ✅ [EHLE dataset](https://huggingface.co/datasets/ropedia-ai/EHLE) on Hugging Face: clips, calibration, reference labels
- ✅ Evaluation code (this repository)
- ✅ Baseline predictions of 14 published systems, with their run settings ([baselines/](baselines/README.md))
- ✅ Script that reproduces the paper's EHLE tables for those systems ([reproduce/](reproduce/README.md))

## 🔧 Installation

```bash
conda create -n ehle python=3.10 -y
conda activate ehle
pip install -e ".[download]"
```

The scorer needs only NumPy and SciPy. Optional extras:

| Extra | Adds | Used by |
|---|---|---|
| `download` | `huggingface_hub` | `python -m ehle.download` |
| `viz` | `opencv-python` | `python -m ehle.visualize` |
| `dev` | `pytest` | `pytest tests/` |

## 📥 Download the Benchmark

The benchmark is one Hugging Face dataset, [`ropedia-ai/EHLE`](https://huggingface.co/datasets/ropedia-ai/EHLE). Scoring
needs only the labels and calibration; videos are needed only to run a system.

| Part | Flag | Size |
|---|---|---|
| Metadata, labels, calibration, frame times | (always) | about 0.3 GiB |
| Left and right videos | `--videos` | about 34 GiB |
| Baseline predictions (14 zips) | `--baselines` | about 3.0 GiB |

```bash
python -m ehle.download --out data                       # labels + calibration
python -m ehle.download --out data --videos               # + left.mp4 / right.mp4 of every clip
python -m ehle.download --out data --videos --clips 0766e45a 09ede3c2   # selected clips only
python -m ehle.download --out data --baselines            # + baseline predictions
```

<details>
<summary>After downloading, the directory tree looks like this (click to expand)</summary>

```text
data
├── README.md                   dataset card
├── metadata
│   ├── clips.jsonl             one JSON object per clip: source, session, conditions, sublabels, reference set, windows
│   └── clips.parquet           the same, for the Hugging Face viewer
├── clips
│   ├── 0766e45a
│   │   ├── labels.json         reference labels (boxes, sides, owners, visibility, tracks, keypoints, ignore regions)
│   │   ├── calib.json          rectified pinhole intrinsics and stereo baseline
│   │   ├── frames.csv          frame index -> capture time
│   │   ├── left.mp4            with --videos
│   │   └── right.mp4           with --videos
│   └── ...                     3,600 clips
└── baselines                   with --baselines
    ├── hamer.zip               one run folder per system (docs/predictions.md)
    └── ...
```

</details>

Field-by-field descriptions: [docs/data.md](docs/data.md).

## 🚀 Quick Start

Run your system on every clip and write one JSON per clip plus a `system.json` that declares its outputs and operating point
([docs/predictions.md](docs/predictions.md); a template is in [examples/write_predictions.py](examples/write_predictions.py)).
Then check and score the run:

```bash
python -m ehle.validate --data data --pred my_run          # format and coverage checks
python -m ehle.evaluate --data data --pred my_run          # -> my_run/results.json
python -m ehle.report my_run/results.json --conditions     # headline + per-condition tables
```

To score a released baseline instead:

```bash
python -m ehle.download --out data --baselines
unzip -q data/baselines/hamer.zip -d runs/
python -m ehle.evaluate --data data --pred runs/hamer
```

### Scorer Options

| Option | Values | Meaning |
|---|---|---|
| `--views` | `left` (default), `left right` | views to score; with both, cross-view side agreement is added |
| `--criterion` | `iou50` (default), `iou30`, `centre` | matching rule; `iou30` and `centre` are sensitivity variants |
| `--window` | `clip` (default), `event` | `event` scores only the reviewed frames inside each clip's event window |
| `--kp-reference` | `reviewed` (default), `corrected`, `all` | which reference keypoints PCK uses |
| `--boot` | integer, default 1000 | session-bootstrap resamples for the 95 % intervals (0 = none) |
| `--workers` | integer | parallel processes |

Results are reported for every clip, each source, each condition and sublabel, and each reference set. Groups with fewer than
30 sessions are reported but flagged as not ranked.

## 📊 Hard Conditions

Each clip carries the conditions that two reviewers confirmed (a third settled disagreements); conditions overlap.

| Group | Condition | Key | Key metrics |
|---|---|---|---|
| Presence and ownership | No hands | `no_hands` | false positives per image in the no-hands window |
| | One wearer hand | `one_wearer_hand` | wearer recall, side error, unmatched-output rate |
| | Bystander | `bystander` | owner accuracy, others as wearer, wearer AP50 and recall |
| | Hand-like distractors | `distractor` | false detections per image |
| Interaction and visibility | Crossing | `crossing` | side error, side flips |
| | Hand-hand overlap | `hand_overlap` | wearer recall, side error, dropouts |
| | Hand-object occlusion | `hand_object` | wearer recall, recall on partly hidden hands |
| | Frame boundary | `frame_boundary` (`edge_cut`, `edge_inout`) | wearer recall by sublabel |
| | Small hands | per box | wearer AP50 and recall in the small-hand bin |
| Appearance and motion | Gloves | `gloves` | wearer recall, side error |
| | Low image quality | `low_quality` (`low_light`, `overexposed`, `low_res`) | wearer recall and side error by sublabel |
| | Walking | `walking` | wearer recall, side flips |
| | Fast head motion / blur | `fast_motion` (`fast_head`, `motion_blur`) | wearer recall and side error by sublabel |

Definitions, sublabels and the two reference sets: [docs/conditions.md](docs/conditions.md).

## 📈 Evaluation Metrics

**Task 1: full-frame detection, ownership and consistency.** One-to-one Hungarian matching at IoU ≥ 0.5 on every reviewed frame.

| Category | Metrics |
|---|---|
| Detection (primary) | **wearer AP50**, **wearer recall** |
| Detection (secondary) | precision, all-hand AP50 and recall, recall by box size |
| Extra outputs | false positives per image on images without hands and in confirmed no-hands windows, false detections on hand-like distractors, unmatched-output rate on images with one wearer hand |
| Ownership and side | owner accuracy, other people's hands output as wearer, side error |
| Continuity | side flips and identity switches per 100 matched pairs, dropouts per track, where missed track frames lie, cross-view side agreement |

**Task 2: 2D keypoints.** Keypoint recall@0.1 over all reference joints (missed hands count as failures), PCK@0.05 / 0.1 /
0.15 / 0.2 over each system's own matches, and keypoint coverage, against reviewer-corrected or -confirmed keypoints.

AP is 101-point interpolated and treats detections with equal confidence together, so it does not depend on clip order. 95 %
intervals resample recording sessions 1,000 times. Every definition: [docs/metrics.md](docs/metrics.md).

## 🏆 Results

Left view, every clip, each system at its default operating point. Recall, precision, AP and side error in %.

<!-- LEADERBOARD:START -->
| System | Threshold | Wearer AP50 | Wearer recall | Precision | FP/img (no hands) | Unmatched-output rate | Side error | Side flips /100 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ***Full pipelines*** | | | | | | | | |
| RopediaXHand-Stereo† | — | n/a | 92.5 | 97.9 | 0.01 | 5.2 | 0.3 | 0.07 |
| RopediaXHand-Mono† | — | n/a | 90.4 | 96.2 | 0.02 | 8.3 | 0.4 | 0.18 |
| ViDiHand2 | 0.05 | 84.3 | 88.2 | 84.5 | 0.17 | 32.7 | 0.3 | 0.18 |
| HaMeR | 0.5 | 72.0 | 86.1 | 64.1 | 0.37 | 56.9 | 3.3 | 2.91 |
| WiLoR | 0.3 | 75.4 | 79.4 | 75.2 | 0.16 | 34.8 | 5.0 | 3.09 |
| EgoHand-v1 + RT-DETR | — | n/a | 77.5 | 59.1 | 1.82 | 92.8 | 8.8 | 1.76 |
| HaWoR | — | n/a | 75.5 | 87.4 | 0.21 | 23.1 | 2.3 | 0.54 |
| MINT | 0.5 | 67.1 | 74.4 | 72.3 | 0.24 | 44.9 | 0.5 | 0.29 |
| ACE-Ego-Hand | 0.5 | 44.1 | 64.2 | 64.4 | 0.10 | 45.2 | 0.6 | 0.28 |
| ***Detectors*** | | | | | | | | |
| RopediaXHand-Detector† | — | 94.3 | 93.4 | 95.3 | 0.10 | 11.8 | 1.7 | 1.00 |
| Hands23 | 0.7 | 86.9 | 86.8 | 80.3 | 0.18 | 29.2 | 7.4 | 3.61 |
| RTMW whole-body | 0.3 | 71.6 | 86.6 | 57.0 | 0.89 | 62.6 | 2.4 | 1.78 |
| WiLoR detector | 0.3 | 77.2 | 79.3 | 75.2 | 0.16 | 34.7 | 5.1 | 3.16 |
| NVIDIA RT-DETR, raw | 0.5 | 71.9 | 72.0 | 77.1 | 0.24 | 37.2 | 22.4 | 8.84 |
| NVIDIA RT-DETR, per-frame mode | 0.5 | 66.3 | 71.0 | 74.7 | 0.26 | 46.5 | 22.1 | 8.63 |
| MediaPipe Hands | — | n/a | 45.7 | 96.3 | 0.01 | 3.0 | 14.4 | 8.40 |
| InterFormer (EgoHOS) | 0 | 3.1 | 15.2 | 13.4 | 0.25 | 84.9 | 3.3 | 0.75 |
<!-- LEADERBOARD:END -->

† Ropedia's own systems, scored with the same scorer as the other rows. Their predictions and run settings are not
released, so these rows cannot be reproduced from this repository. RopediaXHand-Stereo uses both camera views; every other
row uses the left view only.

**2D keypoints (left view).** Reference: the 77,389 wearer hand-frames whose keypoints a reviewer corrected or confirmed
(`kp_status`). Keypoint recall@0.1 = share of all reference joints within 0.1 × the longer side of the reference keypoint
box, with the joints of missed hands counted as failures. Coverage = share of reference hands matched by an output with
keypoints (same side, box IoU ≥ 0.3); PCK is over each system's own matched hands, so it is comparable only between systems
with similar coverage.

<!-- KEYPOINTS:START -->
| System | Keypoint recall@0.1 | Coverage | PCK@0.05 | PCK@0.1 | PCK@0.2 |
|---|---:|---:|---:|---:|---:|
| HaMeR | 43.2 | 70.2 | 34.4 | 61.5 | 81.8 |
| RTMW whole-body | 36.1 | 67.9 | 31.4 | 53.2 | 74.9 |
| WiLoR | 36.0 | 52.6 | 38.1 | 68.5 | 88.7 |
| WiLoR detector | 32.0 | 52.5 | 31.1 | 60.8 | 83.8 |
| ViDiHand2 | 31.7 | 82.3 | 15.4 | 38.5 | 67.0 |
| EgoHand-v1 + RT-DETR | 20.3 | 49.8 | 17.4 | 40.8 | 67.3 |
| HaWoR | 18.3 | 43.3 | 14.7 | 42.4 | 76.6 |
| MediaPipe Hands | 14.1 | 21.7 | 35.9 | 64.9 | 85.9 |
| ACE-Ego-Hand | 13.5 | 69.5 | 5.5 | 19.5 | 52.7 |
| MINT | 13.4 | 64.0 | 6.2 | 21.0 | 50.9 |
<!-- KEYPOINTS:END -->

Per-condition tables: `python -m ehle.report results/*.json --conditions`.

## 📖 Baselines

Predictions of every published system above (every row without †) are released on Hugging Face, each run with its released
code and weights, without reference boxes, at its default operating point.

- **Full pipelines** (receive the five-second clip): EgoHand-v1 + RT-DETR, HaWoR, WiLoR, HaMeR, ACE-Ego-Hand, MINT, ViDiHand2
- **Detectors** (receive each frame on its own): Hands23, RTMW whole-body, WiLoR detector, NVIDIA RT-DETR (raw and per-frame
  mode), MediaPipe Hands, InterFormer (EgoHOS)

Code versions, checkpoints, operating points and box conventions for every published row: [baselines/README.md](baselines/README.md).

### Adding a System

Write a run folder in the format of [docs/predictions.md](docs/predictions.md), check it with `python -m ehle.validate`, and
score it with `python -m ehle.evaluate`. To have it listed, open a pull request that adds its `system.json`, the commands
used, and the `results.json` produced by the scorer.

## 🔁 Reproducing the Paper

```bash
python -m ehle.download --out data --baselines
python reproduce/paper_tables.py --data data --out paper_repro --workers 16
```

The script scores the released baselines and compares every EHLE table cell of the paper's external systems with the printed
value; see [reproduce/](reproduce/README.md) for what is covered and the result.

## 📚 Documentation

- [docs/data.md](docs/data.md): files, calibration, labels, scoring frame
- [docs/predictions.md](docs/predictions.md): prediction files and `system.json`
- [docs/metrics.md](docs/metrics.md): matching rules and every measure
- [docs/conditions.md](docs/conditions.md): the 13 hard conditions and their key metrics
- [baselines/README.md](baselines/README.md): how each published system was run

## ⚖️ Rules

The benchmark is one test set with no development split: do not train or tune on it. Use one fixed configuration for all
clips, chosen without the labels, and report the views, temporal context and operating point in `system.json`.

## 🤝 Citation

If EHLE is useful for your research, please cite:

```bibtex
@article{ropedia2026ehle,
  title   = {Ego Hands' Last Exam},
  author  = {Hui En Pang and Fangzhou Hong and Hanfei Zhao and Xinhao Ji and Tianqi Liu and Kairui Hu and Rui Qian and Bo Zhou and Zhaoxi Chen and Ziwei Liu},
  journal = {Ropedia Technical Report},
  year    = {2026}
}
```

## 📄 License

- **Evaluation code** (this repository): [Apache-2.0](LICENSE).
- **Benchmark data** (Hugging Face `ropedia-ai/EHLE`): [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/);
  clips from Xperience-10M also follow the Xperience-10M terms (see the
  [dataset card](https://huggingface.co/datasets/ropedia-ai/EHLE)).

Baseline predictions were produced with third-party code and weights, which remain subject to their own licenses.

## 🙏 Acknowledgments

EHLE includes clips from [Xperience-10M](https://huggingface.co/datasets/ropedia-ai/xperience-10m). We thank the authors of
the systems evaluated here for releasing their code and weights.

<details>
<summary><b>Full pipelines</b> (click to expand)</summary>

- [EgoHand-v1](https://huggingface.co/nvidia/EgoHand-v1) ([IsaacCapture](https://github.com/NVIDIA/IsaacCapture)) with [RT-DETR hand detector](https://huggingface.co/nvidia/RT-DETR-Hand-Detector-v1)
- [HaWoR](https://github.com/ThunderVVV/HaWoR)
- [WiLoR](https://github.com/rolpotamias/WiLoR)
- [HaMeR](https://github.com/geopavlakos/hamer)
- [ACE-Ego-Hand](https://github.com/ggxxii/ACE-Ego-Hand)
- [MINT](https://github.com/wuji-technology/wuji-ego-mint)
- [ViDiHand2](https://github.com/NTUYWANG103/ViDiHand)

</details>

<details>
<summary><b>Detectors</b> (click to expand)</summary>

- [Hands23](https://github.com/EvaCheng-cty/hands23_detector)
- [RTMW](https://github.com/open-mmlab/mmpose) (MMPose)
- [WiLoR detector](https://github.com/rolpotamias/WiLoR)
- [NVIDIA RT-DETR hand detector](https://huggingface.co/nvidia/RT-DETR-Hand-Detector-v1)
- [MediaPipe Hands](https://github.com/google-ai-edge/mediapipe)
- [InterFormer (EgoHOS)](https://github.com/owenzlz/EgoHOS)

</details>
