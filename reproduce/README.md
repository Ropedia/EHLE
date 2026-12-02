# Reproducing the paper's tables

`paper_tables.py` re-scores the released baseline predictions with the public scorer and compares every EHLE table cell of
the paper's external systems with the printed value (`paper_values.json`, extracted from the paper's LaTeX).

```bash
pip install -e ".[download]"
python -m ehle.download --out data --baselines          # labels, calibration and the baseline zips (no videos needed)
python reproduce/paper_tables.py --data data --out paper_repro --workers 16
```

The script unzips the baselines into `paper_repro/runs/`, scores each run four times (left view, plus the right view where the
run has one; IoU 0.3; centre matching; event windows) into `paper_repro/scores/`, and writes `paper_repro/scores/comparison.md`
with every cell that differs or is not covered. It exits with status 1 if any reproduced value differs from the paper.
Scoring takes about one minute per system on 16 cores.

## What is compared

All EHLE tables of the paper that report the released systems: detection (Tables `detroster`, `detroster_more`), presence and
ownership (`presence_main`, `owner`), side and continuity (`consistency_main`, `cond_cons`, `trackcov`), the condition tables
(`interaction_main`, `appearance_main`, `conditions_heat`, `cond_det`, `cond_full`, `cond_sub_ci`), event windows
(`eventwin`), matching rules (`matchrule`), box size (`sizerecall`), unmatched outputs (`unmatched`, first, sixth and last
columns) and keypoint recall (`pck_bench`, last column). Rows of the paper's own systems are not part of the release.

A cell counts as reproduced when the printed value is identical. For cells with a 95 % interval, the point value must be
identical and the interval endpoints agree to resampling noise: intervals resample recording sessions in sorted session-id
order, and the released session ids are salted hashes, so the same seeded draws select different sessions than in the paper's
run (endpoints differ by at most one unit of the last printed digit or 15 % of the interval width).

Two conventions to know:

- **Gloves.** The paper's gloves column is the 200-clip glove set. Two Xperience-10M clips also carry the `gloves` tag in the
  metadata; `paper_tables.py` scores the glove set as the gloves-tagged Ropedia recordings (`paper:gloves`), while the
  standard `condition=gloves` group of `ehle.evaluate` includes all 202 tagged clips.
- **Event windows.** `eventwin` scores Xperience-10M clips of the crossing and fast-head-motion conditions inside their
  `event_window` (`ehle.evaluate --window event`), with whole-clip values in parentheses.

## Result

On the released labels and baseline predictions, 2,617 of the 2,623 covered cells reproduce: 2,445 identically and 172
with the identical point value and interval endpoints within resampling noise. Six cells differ by 0.1:

| Cells | Cause |
|---|---|
| NVIDIA RT-DETR, raw: enters-or-leaves recall (`interaction_main`, `cond_det`, `cond_sub_ci`) | one of 140,693 wearer boxes sits at IoU 0.5 with an output; the released coordinates are rounded (labels to 0.001 px, predictions to 0.0001 px), which moves its IoU across the threshold (the recall is 68.45 %, on the rounding boundary) |
| WiLoR and WiLoR detector: Ropedia 4.5-8 % recall (`sizerecall`) | the same effect on one of 992 boxes (IoU 0.499999 after rounding) |
| HaMeR: small-hand AP50 (`cond_det`) | the paper's value (45.8) keeps tied scores in pooled clip order; the scorer evaluates tied scores together (45.7). 87 % of HaMeR's detections on small-hand images share their score with another detection |

## Not covered

| Cells | Why |
|---|---|
| `pck_bench`: PCK@0.1 on the common set and on edited references | defined on the hand-frames that all nine compared pipelines match, which needs the outputs of the paper's own systems |
| `trackcov`: gap-length columns (median, 90th percentile, share longer than 1 s) | timing of internal gaps from frame timestamps, outside the public scorer |
| `unmatched`: breakdown columns (loose, duplicate, not-a-hand, no labelled hand; one-wearer-image shares) | per-output classification outside the public scorer |
| `cond_full`: no-hands column | no wearer hands in the scored window (printed as --) |

Tables on supplied reference boxes (`pck_samebox`), 3D placement (`bench3d`), other benchmarks and the human study use inputs
that are not part of this release.
