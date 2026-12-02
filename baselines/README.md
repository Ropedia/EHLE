# Baselines

Predictions of 14 published systems on every EHLE clip are released on Hugging Face
([`baselines/<system>.zip`](https://huggingface.co/datasets/ropedia-ai/EHLE/tree/main/baselines), one run folder each, in the
format of [docs/predictions.md](../docs/predictions.md)). Every system was run with its released code and weights, without
access to reference boxes, at its default operating point (or one fixed before scoring). Full pipelines received the
five-second clip; detectors received each frame on its own.

## Quick Start

```bash
python -m ehle.download --out data --baselines
unzip -q data/baselines/hamer.zip -d runs/
python -m ehle.evaluate --data data --pred runs/hamer
```

To reproduce the paper's tables from these runs, see [reproduce/](../reproduce/README.md). Their scores are in the
[main README](../README.md#-results).

## Supported Baselines

| Baseline (`system`) | Type | Code | Context | Views | Outputs |
|---|---|---|---|---|---|
| EgoHand-v1 + RT-DETR (`egohand`) | full pipeline | [NVIDIA/IsaacCapture](https://github.com/NVIDIA/IsaacCapture) | the clip | left | side, wearer only, track ids, 2D keypoints |
| HaWoR (`hawor`) | full pipeline | [ThunderVVV/HaWoR](https://github.com/ThunderVVV/HaWoR) | the clip | left | side, wearer only, track ids, 2D keypoints |
| WiLoR (`wilor`) | full pipeline | [rolpotamias/WiLoR](https://github.com/rolpotamias/WiLoR) | single frame | left | score, side, 2D keypoints |
| HaMeR (`hamer`) | full pipeline | [geopavlakos/hamer](https://github.com/geopavlakos/hamer) | single frame | left | score, side, 2D keypoints |
| ACE-Ego-Hand (`ace_ego_hand`) | full pipeline | [ggxxii/ACE-Ego-Hand](https://github.com/ggxxii/ACE-Ego-Hand) | the clip | left | score, side, wearer only, track ids, 2D keypoints |
| MINT (`mint`) | full pipeline | [wuji-technology/wuji-ego-mint](https://github.com/wuji-technology/wuji-ego-mint) | the clip | left | score, side, wearer only, track ids, 2D keypoints |
| ViDiHand2 (`vidihand2`) | full pipeline | [NTUYWANG103/ViDiHand](https://github.com/NTUYWANG103/ViDiHand) | the clip | left, right | score, side, wearer only, track ids, 2D keypoints |
| Hands23 (`hands23`) | detector | [EvaCheng-cty/hands23_detector](https://github.com/EvaCheng-cty/hands23_detector) | single frame | left | score, side |
| RTMW whole-body (`rtmw`) | detector | [open-mmlab/mmpose](https://github.com/open-mmlab/mmpose) | single frame | left | score, side, 2D keypoints |
| WiLoR detector (`wilor_detector`) | detector | [rolpotamias/WiLoR](https://github.com/rolpotamias/WiLoR) | single frame | left, right | score, side, 2D keypoints |
| NVIDIA RT-DETR, raw (`rtdetr_raw`) | detector | [nvidia/RT-DETR-Hand-Detector-v1](https://huggingface.co/nvidia/RT-DETR-Hand-Detector-v1) | single frame | left, right | score, side |
| NVIDIA RT-DETR, per-frame mode (`rtdetr_per_frame`) | detector | [nvidia/RT-DETR-Hand-Detector-v1](https://huggingface.co/nvidia/RT-DETR-Hand-Detector-v1) | single frame | left, right | score, side |
| MediaPipe Hands (`mediapipe_hands`) | detector | [google-ai-edge/mediapipe](https://github.com/google-ai-edge/mediapipe) | single frame | left, right | side, 2D keypoints |
| InterFormer (EgoHOS) (`interformer_egohos`) | detector | [owenzlz/EgoHOS](https://github.com/owenzlz/EgoHOS) | single frame | left | score, side |

"Wearer only": every output claims to be one of the camera wearer's hands. Systems without this mark do not assign
ownership. Systems without a score have no wearer AP50. Right-view predictions were produced independently of the left view;
`python -m ehle.evaluate --views left right` scores both views and cross-view side agreement for them.

## Run Settings

### Full Pipelines

| System | Code and weights | Views and context | Operating point | Scored box |
|---|---|---|---|---|
| EgoHand-v1 + RT-DETR | NVIDIA/IsaacCapture @ a74babb, run_egohand_inference_pipeline.py; nvidia/EgoHand-v1 egohand_s060000.ckpt; nvidia/RT-DETR-Hand-Detector-v1 | left view, true intrinsics; the clip | no score; shipped rtdetr.yaml (tracking and box smoothing on); `--dtype bfloat16` | 21 projected joints + 15 % |
| HaWoR | ThunderVVV/HaWoR @ 66c7d41, demo.py up to hawor_motion_estimation; hawor.ckpt; WiLoR detector.pt | left view, true focal length; the clip | detector 0.2 with ByteTrack, at most one left and one right box per frame (demo) | 21 projected joints + 15 % |
| WiLoR | rolpotamias/WiLoR @ fcb9113, demo.py; wilor_final.ckpt + detector.pt | left view; single frame | 0.3 (demo) | detector box |
| HaMeR | geopavlakos/hamer demo.py chain; hamer.ckpt; ViTDet-H cascade Mask R-CNN; ViTPose+-H whole-body | left view; single frame | more than 3 hand keypoints above 0.5; person score above 0.5 (demo) | 21 projected joints + 15 % |
| ACE-Ego-Hand | ggxxii/ACE-Ego-Hand @ 59da83b; K-given checkpoint, tiled mode | left view, true intrinsics; the clip (at most 832 px wide) | presence 0.5 (repository rule) | 21 projected joints + 15 % |
| MINT | wuji-technology/wuji-ego-mint @ 1bd21e4, mint_step2.yaml, chunked camera, smooth hands; mint_v1 | left view, camera predicted; the clip | presence 0.5 (repository rule) | 21 projected joints + 15 %, predicted camera |
| ViDiHand2 | NTUYWANG103/ViDiHand @ 23cf80c; HF WANG-XIXI/ViDiHand `vidihand_v2`, autoregressive mode, 480-px short side | left view, true intrinsics; the clip (right view run separately) | presence 0.05 | 21 projected joints + 15 % |

### Detectors

| System | Code and weights | Operating point | Scored box |
|---|---|---|---|
| Hands23 | EvaCheng-cty/hands23_detector @ 1bc0f91 on detectron2 0.6; model_hands23.pth | 0.7 (demo hand threshold) | detector box |
| RTMW whole-body | mmpose 1.3.2 / mmdet 3.2.0; rtmw-x cocktail14 384x288 + rtmdet-m person | hand score = mean of the 21 hand-keypoint scores / 10 ≥ 0.3; person boxes ≥ 0.3 plus one whole-frame instance | hand keypoint extent + 15 % of the larger side |
| WiLoR detector | ultralytics 8.4.37; WiLoR detector.pt (YOLOv8-pose) | 0.3 (WiLoR demo) | detector box |
| NVIDIA RT-DETR, raw | onnxruntime 1.21.1; nvidia/RT-DETR-Hand-Detector-v1 hand_detector.onnx; release pre-processing (640 x 640 squash) | 0.5 (release default); every query kept, score = max(left, right), side = argmax | detector box |
| NVIDIA RT-DETR, per-frame mode | as above | score > 0.5, top-1 box per hand class (release per-frame mode, no tracker) | detector box |
| MediaPipe Hands | MediaPipe 0.10.21 HandLandmarker, IMAGE mode | no score; detection / presence confidence 0.5; num_hands 4 | landmark extent + 8 % of the larger side |
| InterFormer (EgoHOS) | mmseg 1.2.2 InterFormer; interformer_egohos.pth | every connected component of the left / right hand classes | mask component extent |

## Adding a System

Write a run folder in the format of [docs/predictions.md](../docs/predictions.md), check it with `python -m ehle.validate`,
and score it with `python -m ehle.evaluate`. To have it listed, open a pull request that adds its `system.json`, the commands
used, and the `results.json` produced by the scorer.
