# Metrics

The scorer (`python -m ehle.evaluate`) implements the protocol below. All boxes are compared in the clip's
scoring frame (docs/data.md); predictions are clipped to the scored area and dropped if less than 3 px wide or high there.

## Reference roles and matching

On each reviewed frame and view:

| Role | Boxes |
|---|---|
| `W` wearer hands | label `L` / `R`, not ignored |
| `O` other people's hands | label `O`, not ignored |
| ignore regions | every box with `ignore: true` and every entry of `ignore_regions` |
| not a hand | label `X` (hand-like-distractor clips): a detection on it is a false positive |

Partly and fully hidden wearer hands remain targets.

- **Operating point.** Predictions with `score >= score_threshold` (every box when the system has no score or no threshold).
  One-to-one Hungarian matching to `W ∪ O` at IoU ≥ 0.5, independent of predicted side or owner: pairs that fail the criterion
  cost 10^6, all others 1 − IoU; after the full assignment, failing pairs are discarded. An unmatched prediction that has
  IoU ≥ 0.5 with an ignore region is ignored; every other unmatched prediction is a false positive.
- **AP.** Every retained prediction, COCO-style greedy matching in descending score (each takes the unused valid target with the
  highest IoU), 101-point interpolated AP pooled over all images. Predictions with equal confidence are evaluated together (one
  point of the precision-recall curve per distinct score), so AP does not depend on clip or frame order; this matters for systems
  whose confidence saturates at 1.0. AP with reference boxes but no predictions is 0.
- `--criterion iou30` and `--criterion centre` (prediction centre inside the reference box; cost = centre distance / reference
  diagonal) are sensitivity variants.
- `--window event` scores only the reviewed frames inside each clip's `event_window` (docs/data.md). Matching is per frame and
  unchanged; tracks, flips and dropouts are those inside the window.
- Every retained prediction counts as a hand prediction, whatever owner the system assigns to it.

## Task 1: detection, ownership and consistency

| Measure | Definition |
|---|---|
| **Wearer AP50** (primary) | AP with `W` as targets; `O` boxes and ignore regions are ignore regions |
| **Wearer recall** (primary) | matched `W` boxes / all `W` boxes |
| Precision | matches to `W ∪ O` / (matches + false positives) |
| All-hand AP50, recall | targets `W ∪ O` (secondary: other people's hands are labelled only where they were proposed and confirmed) |
| FP/image, empty images | unmatched, non-ignored predictions per image with no `W`, `O` or ignore box (an `X` box does not exclude an image) |
| FP/image, no-hands windows | the same count per image inside the confirmed no-hands window of no-hands clips |
| Unmatched-output rate | share of images with exactly one `W` box that hold at least one false positive (second or loose boxes on a labelled hand, outputs on no labelled hand and real but unlabelled hands all count) |
| Unmatched outputs per 100 frames | false positives × 100 / scored images (`unmatched_per_100_frames`) |
| Not-a-hand hit rate | share of `X` boxes with an operating-point prediction at IoU ≥ 0.5 (diagnostic) |
| False detections on distractor clips | per image on clips confirmed to show hand-like distractors: retained predictions with IoU < 0.2 to every `W` / `O` box and IoU < 0.5 to every ignore region |
| Recall on partly hidden hands | recall over `W` boxes marked `partly_hidden` |
| Small hands | AP50 and recall over the small-hand bin: Xperience-10M visible `W` boxes with short side 4.5–8 % of the 512-px frame and at least 2 % inside every border (for AP, other `W` boxes are ignore regions and false positives count only on images holding a small box) |
| Recall by box size | `size_recall`: recall of visible `W` boxes that lie at least 2 % of the scored-area height inside every border of the scored area, binned by short side as a share of that height: < 4.5, 4.5–8 (both ends included), 8–12, 12–16, 16–24, ≥ 24 %. The 4.5–8 % bin on Xperience-10M is the small-hand bin |
| Side error | 1 − side accuracy; side accuracy = correct sides / matched `W` boxes whose prediction has a side. Reported with wearer recall and side-output coverage (matched `W` boxes with a side / matched `W` boxes) |
| Owner accuracy | `probability` systems: matched hands whose predicted owner (`p_other ≥ 0.5` = other) is correct / matched hands with a `p_other`. `wearer_only` systems: every output claims the wearer, so owner accuracy = matched `W` / all matches. `none`: n/a |
| Others as wearer | labelled `O` boxes matched by an output that claims the wearer / all `O` boxes (`none` systems: their share of `O` boxes output is reported separately as `others_output_share`, not ranked) |
| Side flips per 100 | per reference wearer track, successive matched observations (pairs may be separated by misses) with the same reference side and a predicted side at both: flips × 100 / pairs |
| Dropouts per track | maximal runs of unmatched frames between two matched frames of a track, divided by tracks matched at least once; never-matched tracks are reported separately (`never_matched_track_share`) |
| Where missed track frames lie | shares of all track frames (`W` boxes) that lie in never-matched tracks, before a track's first match, after its last match, or in an internal gap (`never_matched_frame_share`, `lead_in_share`, `trailing_share`, `internal_gap_share`); with wearer recall they sum to 1 |
| Identity switches per 100 | as side flips, with the predicted `track_id` in place of the side (systems with track ids) |
| Cross-view side agreement | wearer hands matched in both views of the same frame (matching to `W` only, per view): share with equal predicted sides, and share correct in both views. Agreement alone does not establish correctness |

## Task 2: keypoints

Reference 2D keypoints (`kp2d`, left view; `corrected` and `confirmed` hand-frames by default, `--kp-reference`) are scored
after same-side matching (when the system outputs a side) at box IoU ≥ 0.3, best IoU per reference hand, at the operating
point. A joint is correct within α × the longer side of the reference keypoint box (minimum 8 px in the scoring frame).

| Measure | Definition |
|---|---|
| `kp_recall@α` | correct joints / all reference joints; joints of reference hands without a matched prediction carrying keypoints (and of clips without a prediction file) fail. `kp_recall@0.1` is the keypoint recall of the paper |
| `pck@α` | correct joints / joints of matched reference hands (α = 0.05, 0.1, 0.15, 0.2); `pck_corrected@α` uses only `corrected` hand-frames |
| `kp_coverage` | reference hands with a matched prediction carrying keypoints / all reference hands |

PCK over each system's own matches is not comparable across systems with different coverage; compare `kp_recall`, or PCK on a
common set of hand-frames that every compared system matches.

## Aggregation and uncertainty

- Counts are pooled within each view and group. Each clip contributes once to the overall result and once to each of its
  confirmed conditions, sublabels, source and reference set.
- 95 % intervals (`ci95`) for wearer AP50, wearer recall, precision, side accuracy, unmatched-output rate, owner accuracy,
  others as wearer, never-matched track share, dropouts per track, small-hand and partly-hidden recall and `kp_recall@0.1`
  resample recording sessions 1,000 times (seed 0); AP inside a resample uses 1,000-bin score histograms per session. Groups with fewer than 30 sessions are reported but not
  ranked (`ranked: false`).
- A measure with an empty denominator is n/a.
- Left-view results are primary.
