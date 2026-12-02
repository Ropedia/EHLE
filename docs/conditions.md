# Hard conditions

13 conditions in three groups. Clip-level conditions are reviewer-confirmed tags (`conditions` in `metadata/clips.jsonl`):
a tag is confirmed when both reviewers marked it, or when a third reviewer settled a disagreement. Conditions overlap.
Condition results use every reviewed frame of the clips carrying the tag; no-hands results use the confirmed no-hands window,
and small-hand results use individual boxes.

| Condition | Key | Definition | Failure it exposes | Key metrics |
|---|---|---|---|---|
| **Presence and ownership** | | | | |
| No hands | `no_hands` | No real hand of anyone is visible in the event window | Hands reported where none are visible | FP/image in the no-hands window |
| One wearer hand | `one_wearer_hand` | Exactly one wearer hand is visible; the other is outside the image or fully hidden | An extra prediction or a wrong side | Wearer recall; side error; unmatched-output rate |
| Bystander | `bystander` | A real hand of someone other than the wearer is visible, at any distance | Another person's hand taken as the wearer's | Owner accuracy; others as wearer; wearer AP50 and recall |
| Hand-like distractors | `distractor` | Feet, reflected hands, hands on screens or posters, mannequins or empty gloves are visible (labelled not a hand, `X`); real hands may also be present | A look-alike detected as a hand | False detections per image |
| **Interaction and visibility** | | | | |
| Crossing | `crossing` | The wearer's hands swap left-right order in the image (not arms crossed throughout, not hands stacked on their own sides) | Side assigned from image position | Side error; side flips |
| Hand-hand overlap | `hand_overlap` | Another hand hides part or all of a wearer hand (overlapping boxes alone do not qualify) | A hand missed, two hands merged, sides swapped | Wearer recall; side error; dropouts |
| Hand-object occlusion | `hand_object` | An object hides part or all of a wearer hand (holding without occluding does not qualify) | A partly hidden hand missed | Wearer recall; recall on partly hidden hands |
| Frame boundary | `frame_boundary` | `edge_cut`: part of a wearer hand lies outside the image. `edge_inout`: a wearer hand enters or leaves the image | A cut, entering or leaving hand missed | Wearer recall by sublabel |
| Small hands | per box | Xperience-10M visible wearer box, short side 4.5–8 % of the frame height (about 23–41 px at 512 px), at least 2 % inside every border | A hand with few pixels missed | Wearer AP50 and recall in the bin |
| **Appearance and motion** | | | | |
| Gloves | `gloves` | A wearer hand wears a glove of any kind (gloved hands are hands) | A gloved hand missed or given the wrong side | Wearer recall; side error |
| Low image quality | `low_quality` | `low_light`: hand outlines hard to see. `overexposed`: hand detail washed out. `low_res`: fingers cannot be told apart. Judged on the hand | A hand missed or its side confused when detail is lost | Wearer recall and side error by sublabel |
| Walking | `walking` | The wearer is walking; hands may be anywhere, including outside the image | Hands missed or swapped while walking | Wearer recall; side flips |
| Fast head motion / blur | `fast_motion` | `fast_head`: the view jumps within a few frames. `motion_blur`: a hand or the whole image is smeared | A hand missed or its side confused during fast motion | Wearer recall and side error by sublabel |

## Reference sets

- `clean`: clips around a 2.5-second window in which an automatic hand detector finds exactly one confident hand of each side
  on every frame, away from the image border.
- `random`: Xperience-10M windows sampled uniformly over time (at most one clip per episode and three per session).

`python -m ehle.report results.json --conditions` prints the key metrics of every condition.
