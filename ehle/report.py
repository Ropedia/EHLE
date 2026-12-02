"""Markdown tables from one or more results.json files.

    python -m ehle.report results_a.json [results_b.json ...] [--view left] [--conditions]
"""
from __future__ import annotations

import argparse
import json

from .conditions import CONDITIONS, GROUPS, HEADLINE

PERCENT = {"wearer_ap50", "wearer_recall", "precision", "all_hand_ap50", "all_hand_recall", "partly_hidden_recall", "small_recall",
           "small_ap50", "unmatched_output_rate", "side_error", "side_accuracy", "owner_accuracy", "others_as_wearer",
           "never_matched_track_share", "cross_view_side_agreement", "cross_view_both_correct", "pck@0.05", "pck@0.1", "pck@0.2"}
SHORT = {"wearer_ap50": "AP50", "wearer_recall": "Recall", "precision": "Precision", "fp_per_image_empty": "FP/img (empty)",
         "fp_per_image_no_hands_window": "FP/img", "unmatched_output_rate": "Unmatched", "side_error": "Side err.",
         "side_flips_per_100": "Flips/100", "owner_accuracy": "Owner acc.", "others_as_wearer": "Others as wearer",
         "distractor_false_per_image": "False/img", "dropouts_per_track": "Dropouts/track",
         "partly_hidden_recall": "Recall (partly hidden)", "small_ap50": "AP50", "small_recall": "Recall"}


def fmt(key, v):
    if v is None:
        return "n/a"
    return f"{100 * v:.1f}" if key in PERCENT else f"{v:.2f}"


def headline_table(*reports, view="left") -> str:
    rows = ["| System | " + " | ".join(SHORT.get(k, k) for k in HEADLINE) + " |", "|---|" + "---:|" * len(HEADLINE)]
    for rep in reports:
        g = rep["views"].get(view, {}).get("groups", {}).get("all")
        if g is None:
            continue
        rows.append(f"| {rep['system']['name']} | " + " | ".join(fmt(k, g.get(k)) for k in HEADLINE) + " |")
    return "\n".join(rows)


def condition_tables(*reports, view="left") -> str:
    out = []
    for gname, conds in GROUPS.items():
        cols = []
        for c in conds:
            spec = CONDITIONS[c]
            group = "all" if spec.get("per_box") else f"condition={c}"
            for k in spec["key_metrics"]:
                cols.append((spec["name"], group, k))
            for s in spec.get("sublabels", ()):
                cols.append((f"{spec['name']}: {s}", f"sublabel={s}", "wearer_recall"))
        out.append(f"\n**{gname.replace('_', ' ').capitalize()}**\n")
        out.append("| System | " + " | ".join(f"{n} {SHORT.get(k, k)}" for n, _, k in cols) + " |")
        out.append("|---|" + "---:|" * len(cols))
        for rep in reports:
            G = rep["views"].get(view, {}).get("groups", {})
            cells = []
            for _, group, k in cols:
                g = G.get(group)
                cells.append("n/a" if g is None else fmt(k, g.get(k)) + ("" if g.get("ranked", True) else "†"))
            out.append(f"| {rep['system']['name']} | " + " | ".join(cells) + " |")
    out.append("\n† fewer than 30 sessions: reported, not ranked.")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("results", nargs="+")
    ap.add_argument("--view", default="left", choices=["left", "right"])
    ap.add_argument("--conditions", action="store_true", help="also print the per-condition key-metric tables")
    a = ap.parse_args(argv)
    reps = [json.load(open(p)) for p in a.results]
    print(headline_table(*reps, view=a.view))
    if a.conditions:
        print(condition_tables(*reps, view=a.view))


if __name__ == "__main__":
    main()
