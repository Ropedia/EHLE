"""The 13 hard conditions, their sublabels and the key metrics reported for each (docs/conditions.md).

Condition labels are clip-level reviewer-confirmed tags in ``metadata/clips.jsonl`` (``conditions``, ``sublabels``), except
small hands, which is a per-box size bin computed by the scorer. Conditions overlap: a clip contributes to every condition
it carries and once to the overall result.
"""
from __future__ import annotations

GROUPS = {
    "presence_and_ownership": ("no_hands", "one_wearer_hand", "bystander", "distractor"),
    "interaction_and_visibility": ("crossing", "hand_overlap", "hand_object", "frame_boundary", "small_hands"),
    "appearance_and_motion": ("gloves", "low_quality", "walking", "fast_motion"),
}

CONDITIONS = {
    "no_hands": dict(
        name="No hands", definition="No real hand of anyone is visible in the event window.",
        key_metrics=("fp_per_image_no_hands_window",)),
    "one_wearer_hand": dict(
        name="One wearer hand", definition="Exactly one wearer hand is visible; the other is outside the image or fully hidden.",
        key_metrics=("wearer_recall", "side_error", "unmatched_output_rate")),
    "bystander": dict(
        name="Bystander", definition="A real hand belonging to someone other than the wearer is visible, at any distance.",
        key_metrics=("owner_accuracy", "others_as_wearer", "wearer_ap50", "wearer_recall")),
    "distractor": dict(
        name="Hand-like distractors",
        definition="Feet, reflected hands, hands on screens or posters, mannequins or empty gloves are visible "
                   "(labelled not a hand); real hands may also be present.",
        key_metrics=("distractor_false_per_image",)),
    "crossing": dict(
        name="Crossing", definition="The wearer's hands swap left-right order in the image.",
        key_metrics=("side_error", "side_flips_per_100")),
    "hand_overlap": dict(
        name="Hand-hand overlap", definition="Another hand, the wearer's or someone else's, hides part or all of a wearer hand.",
        key_metrics=("wearer_recall", "side_error", "dropouts_per_track")),
    "hand_object": dict(
        name="Hand-object occlusion", definition="An object hides part or all of a wearer hand.",
        key_metrics=("wearer_recall", "partly_hidden_recall")),
    "frame_boundary": dict(
        name="Frame boundary", definition="Part of a wearer hand lies outside the image (edge_cut), or a wearer hand enters or "
                                          "leaves the image (edge_inout).",
        key_metrics=("wearer_recall",), sublabels=("edge_cut", "edge_inout")),
    "small_hands": dict(
        name="Small hands", definition="Per-box size bin on Xperience-10M: visible wearer box with short side 4.5-8 % of the "
                                       "frame height, at least 2 % of the frame inside every border.",
        key_metrics=("small_ap50", "small_recall"), per_box=True),
    "gloves": dict(
        name="Gloves", definition="A wearer hand wears a glove of any kind. Gloved hands are labelled as hands.",
        key_metrics=("wearer_recall", "side_error")),
    "low_quality": dict(
        name="Low image quality", definition="Hand outlines are hard to see (low_light), washed out (overexposed) or fingers "
                                             "cannot be told apart (low_res).",
        key_metrics=("wearer_recall", "side_error"), sublabels=("low_light", "overexposed", "low_res")),
    "walking": dict(
        name="Walking", definition="The wearer is walking; hands may be anywhere, including outside the image.",
        key_metrics=("wearer_recall", "side_flips_per_100")),
    "fast_motion": dict(
        name="Fast head motion / blur", definition="The view jumps within a few frames (fast_head) or a hand or the whole image "
                                                   "is smeared (motion_blur).",
        key_metrics=("wearer_recall", "side_error"), sublabels=("fast_head", "motion_blur")),
}

REFERENCE_SETS = ("clean", "random")

HEADLINE = ("wearer_ap50", "wearer_recall", "precision", "fp_per_image_empty", "unmatched_output_rate", "side_error",
            "side_flips_per_100")


def clip_groups(metadata: dict) -> dict:
    """{group name: [clip_id, ...]}: all, per source, per condition, per sublabel, per reference set."""
    groups = {"all": sorted(metadata)}
    for cid, m in sorted(metadata.items()):
        groups.setdefault(f"source={m['source']}", []).append(cid)
        for c in m.get("conditions") or []:
            groups.setdefault(f"condition={c}", []).append(cid)
        for s in m.get("sublabels") or []:
            groups.setdefault(f"sublabel={s}", []).append(cid)
        if m.get("reference_set"):
            groups.setdefault(f"reference={m['reference_set']}", []).append(cid)
    return groups
