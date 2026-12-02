# Data format

## Layout

```
metadata/clips.jsonl          one JSON object per clip (also metadata/clips.parquet for the Hugging Face viewer)
clips/<clip_id>/left.mp4      left camera
clips/<clip_id>/right.mp4     right camera
clips/<clip_id>/calib.json    rectified pinhole intrinsics and stereo baseline
clips/<clip_id>/frames.csv    frame index -> capture time (seconds from frame 0)
clips/<clip_id>/labels.json   reference labels
```

`clip_id` is a random 8-character hex string.

## Videos

- Native rectified stereo images: not cropped or resized. Black areas near the borders lie outside the lens's field of view.
- H.264, yuv420p, constant frame rate, no B-frames. Frame 0 is the first decoded frame; frame `k` of `left.mp4` and frame
  `k` of `right.mp4` were captured together.
- Actual capture times are in `frames.csv`; on some clips the spacing is not perfectly even (Xperience-10M clips have
  occasional missing source frames).
- Faces of people other than the camera wearer are pixelated. Labelled hands are never pixelated.

| Source | Image size | fps | Frames per clip |
|---|---|---:|---:|
| Xperience-10M | 512 x 512 | 20 | 101 |
| Ropedia recordings | 1920 x 1088 | 30 | 151 |
| Ropedia recordings (industrial rigs) | 1920 x 1200, 1600 x 1300 | 30 | 151 |

## Calibration (`calib.json`)

```json
{
  "clip_id": "0766e45a",
  "image_size": [1920, 1088],
  "fps": 30,
  "n_frames": 151,
  "rectified": true,
  "camera_model": "pinhole",
  "distortion": null,
  "left":  {"fx": 635.40, "fy": 635.40, "cx": 960.0, "cy": 544.0},
  "right": {"fx": 635.40, "fy": 635.40, "cx": 960.0, "cy": 544.0},
  "baseline_m": 0.139049,
  "T_right_from_left": [[1, 0, 0, -0.139049], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
}
```

Both views are undistorted and stereo-rectified; use the plain pinhole model. Camera frame: x right, y down, z forward, in
metres; the left camera is the reference. Pixel coordinates: x right, y down; (0, 0) is the centre of the top-left pixel.

## Clip metadata (`metadata/clips.jsonl`)

| Field | Meaning |
|---|---|
| `clip_id` | random id |
| `source` | `xperience10m` or `ropedia` |
| `width`, `height`, `fps`, `n_frames` | video format |
| `session` | hashed recording session (one device on one day); the unit of the bootstrap intervals |
| `conditions` | reviewer-confirmed hard conditions (docs/conditions.md) |
| `sublabels` | reviewer-confirmed sublabels of frame boundary, low image quality and fast head motion / blur |
| `sampled_condition` | the condition the clip was sampled for (often not confirmed; results use `conditions`) |
| `reference_set` | `clean` or `random` for the two reference sets, else null |
| `event_window` | `[first, last]` reviewed-frame index (0-100) of the event the clip was sampled around |
| `no_hands_window` | `[first, last]` reviewed-frame index of the confirmed no-hands window (no-hands clips only) |
| `has_keypoints` | the clip has left-view 2D keypoints |
| `keypoints_final` | the clip's keypoint review is finished (true on every clip of this release; clips with false are left out of the default keypoint reference) |

## Labels (`labels.json`)

```json
{
  "clip_id": "0766e45a",
  "format_version": 1,
  "scoring_frame": {"x0": 234.0, "y0": 132.0, "sx": 0.35262, "sy": 0.35316, "band": 110, "area": [0, 110, 512, 401]},
  "reviewed_frames": [0, 2, 3, 5, 6, "... 101 video frame indices"],
  "hands": [
    {
      "track": 0,
      "frames": [
        {"label": "L", "box": [852.5, 710.2, 1007.9, 894.0], "box_right": [638.4, 732.0, 813.7, 894.6],
         "visibility": "partly_hidden", "ignore": false},
        null,
        "... one entry per reviewed frame"
      ],
      "interpolated": {"1": {"label": "L", "box": ["..."], "box_right": ["..."], "visibility": "visible", "ignore": false}}
    }
  ],
  "ignore_regions": [{"reviewed_index": 12, "box": [402.0, 233.5, 480.1, 301.9], "box_right": null}]
}
```

- **Reviewed frames.** Reviewers labelled 101 frames per clip: every frame of Xperience-10M clips (20 fps), and two of every
  three frames of Ropedia clips (reviewed frame `i` is video frame `floor(1.5 i + 0.5)`). `reviewed_frames[i]` gives the video
  frame. Only reviewed frames are scored.
- **Hands.** One entry per hand track; `frames[i]` is the hand on reviewed frame `i`, or `null` where the hand has no box.
  `track` is stable within the clip.
- **`label`**: `L` / `R` = the camera wearer's left / right hand; `O` = another person's hand; `X` = not a hand: a hand-like
  look-alike (foot, reflected or printed hand, hand on a screen, mannequin, empty glove), labelled on the hand-like-distractor
  clips. `X` boxes are neither targets nor ignore regions: a detection on them is a false positive.
- **`box`, `box_right`**: `[x1, y1, x2, y2]` in native pixels of the left / right view, or null when the hand is not visible
  in that view. Boxes are amodal whole-hand boxes clipped to the image; a fully hidden wearer hand keeps a box at its
  estimated position.
- **`visibility`**: `visible`, `partly_hidden` or `fully_hidden`.
- **`kp2d`** (wearer hands, left view): 21 x `[x, y]` 2D keypoints in native pixels, joint order as in docs/predictions.md, on
  every wearer hand-frame except those whose hand shape reviewers could not judge.
- **`kp_status`**: `corrected` = a reviewer moved or filled the keypoints; `confirmed` = a reviewer checked the keypoints and
  accepted them unchanged; `unchecked` = automatic keypoints that no reviewer flagged on the box review but that did not go
  through the keypoint review. The scorer's keypoint reference is `corrected` + `confirmed` (`--kp-reference`).
- **`ignore`**: true on boxes left unscored (reviewers could not settle them).
- **`ignore_regions`**: further unscored areas on single reviewed frames (`reviewed_index` 0-100). Ignored boxes and ignore
  regions are treated alike: a detection on them is neither a true nor a false positive.
- **`interpolated`** (Ropedia clips only): boxes on the unreviewed video frames, linearly interpolated between the two
  neighbouring reviewed frames of the same track. Not scored.
- **`scoring_frame`**: scoring happens in the 512-pixel-wide image that reviewers labelled. A native point maps to
  `X = (x - x0) * sx`, `Y = (y - y0) * sy + band`; `area` is the scored region `[x_lo, y_lo, x_hi, y_hi]` in that frame. For
  Xperience-10M clips the map is the identity and the area is the whole frame; for Ropedia clips the area is the central region
  shown to reviewers. Predictions are mapped and clipped to the area by the scorer; you do not need to do it yourself.
- Only left-view boxes were adjudicated; left-view results are primary.
