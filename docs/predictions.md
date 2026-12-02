# Prediction format

A run is one folder:

```
my_run/
  system.json          how the system was run
  <clip_id>.json       one file per clip
```

Run the system on the native frames with the given calibration. No reference box is available to the system.

## Per-clip file

```json
{
  "clip_id": "0766e45a",
  "left": [
    {
      "frame": 0,
      "hands": [
        {"box": [812.0, 604.5, 1010.2, 790.0], "score": 0.97, "side": "right", "p_other": 0.02, "track_id": "3",
         "kp2d": [[901.3, 777.0], "... 21 points"]}
      ]
    },
    {"frame": 1, "hands": []}
  ],
  "right": null
}
```

- `left`, `right`: one entry per processed video frame (`frame` = video frame index). Write every frame, or at least every
  reviewed frame (`labels.json` `reviewed_frames`). `"hands": []` means the frame was processed and nothing was found. A
  reviewed frame without an entry is scored as empty and reported as missing coverage. `"right": null` (or absent) means the
  view was not run.
- Monocular systems run on each view separately; both views can be scored.
- A clip without a file is scored as having no detections and is listed as missing.

| Field | Type | Meaning |
|---|---|---|
| `box` | `[x1, y1, x2, y2]` | native pixels of that view (required) |
| `score` | float 0-1 or null | confidence. Keep low-scoring boxes: AP uses every box, and the scorer applies `score_threshold` itself |
| `side` | `"left"`, `"right"` or null | anatomical side (for the wearer: the wearer's left / right hand) |
| `p_other` | float 0-1 or null | probability that the hand belongs to someone other than the wearer (`>= 0.5` = other person). `"wearer": true/false` is accepted instead |
| `track_id` | string / int or null | stable within the clip and view |
| `kp2d` | 21 x `[x, y]` or null | 2D joints, native pixels, order below |

Joint order (21): 0 wrist; 1-4 thumb; 5-8 index; 9-12 middle; 13-16 ring; 17-20 little finger, each from the base (CMC for the
thumb, MCP for the others) to the tip. Keypoints of a hand cut by the image border may lie outside the image; do not clip them.

Boxes derived from other outputs (for example the extent of projected joints plus a margin) are allowed when the conversion is
fixed in advance and stated in `system.json` (`box_source`).

## `system.json`

```json
{
  "name": "My system",
  "version": "v1.0 (commit abc1234)",
  "views": ["left"],
  "context": "single frame",
  "score_threshold": 0.5,
  "box_source": "detector box",
  "outputs": {"score": true, "side": true, "owner": "none", "track_id": false, "kp2d": true}
}
```

| Field | Meaning |
|---|---|
| `score_threshold` | operating point for every operating-point metric; null = every box. Fix it in advance; labels must not be used to tune it |
| `outputs.score` | false if the system has no confidence (AP is then n/a) |
| `outputs.side` | false if the system does not output a side (side metrics n/a) |
| `outputs.owner` | `probability` (per-box `p_other`), `wearer_only` (the system outputs only the wearer's hands by design, so every output is a wearer claim) or `none` (every hand in view, no owner) |
| `outputs.track_id` | true if `track_id` is filled (identity switches are then scored) |
| `outputs.kp2d` | true if `kp2d` is filled (2D keypoint accuracy, when keypoint references are available) |
| `views`, `context`, `version`, `box_source` | recorded with the results |

Check a run with `python -m ehle.validate --data DATA --pred my_run` before scoring.

## Rules

- One fixed version and configuration for every clip; fully automatic; no per-clip settings.
- Systems may use any frames of the same clip (offline processing is fine) and both views if stated in `views`.
- The benchmark is a single test set: do not train or tune on it.
