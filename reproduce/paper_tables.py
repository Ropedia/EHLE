"""Reproduce the paper's EHLE tables for the released baselines and compare them with the printed values.

    python reproduce/paper_tables.py --data data --baselines data/baselines --out paper_repro [--workers 16]

Steps: unzip every ``<data>/baselines/*.zip`` run into ``<out>/runs/`` (once), score each run with ``ehle.evaluate``
(left view, plus the right view where the run has one; IoU 0.3 and centre matching; event windows), then rebuild every cell
listed in ``paper_values.json`` from the scores and compare the two strings. Writes ``<out>/comparison.md`` (every cell,
paper next to reproduced) and prints a per-table summary. ``--compare-only`` re-uses existing scores.

Cells marked "not covered" depend on inputs the release does not contain (other systems' outputs for common-set PCK, or
per-output diagnostics outside the public scorer); see reproduce/README.md.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from ehle.data import load_metadata  # noqa: E402
from ehle.evaluate import evaluate  # noqa: E402

P, N = 100, 1          # percent scale / raw scale


def extra_groups(meta: dict) -> dict:
    """Clip groups the paper reports that are not standard metadata groups.

    paper:gloves = the 200 glove-set clips (Ropedia recordings with the gloves tag; two Xperience-10M clips also carry the
    tag in the metadata but are not in the glove set). paper:xp_* = Xperience-10M clips of a condition (event-window table)."""
    xp = {c for c, m in meta.items() if m["source"] == "xperience10m"}
    has = lambda c, t: t in (meta[c].get("conditions") or [])  # noqa: E731
    return {"paper:gloves": sorted(c for c in meta if has(c, "gloves") and c not in xp),
            "paper:xp_crossing": sorted(c for c in xp if has(c, "crossing")),
            "paper:xp_fast_motion": sorted(c for c in xp if has(c, "fast_motion"))}


# ---------------------------------------------------------------------------------------------------------------------
# Column specs. ("v", variant, group, key, scale, decimals, interval decimals or None)
#   variant: main (IoU 0.5, all reviewed frames), iou30, centre, event (event windows)
# ("ew", group, key, scale, decimals): "event-window value (whole-clip value)"
# ("owner_label",), ("skip", reason)
# ---------------------------------------------------------------------------------------------------------------------
def V(group, key, scale=P, dec=1, ci=None, variant="main"):
    return ("v", variant, group, key, scale, dec, ci)


C = "condition="
S = "sublabel="
GL = "paper:gloves"
COMMON = "needs the outputs of all nine compared pipelines (common set)"
DIAG = "per-output diagnostic outside the public scorer"
GAPS = "gap-length timing outside the public scorer"
SPECS = {
    "tab:detroster": [V("all", "wearer_ap50"), V("all", "wearer_recall", ci=0), V("all", "precision"), V("all", "unmatched_output_rate"),
                      V("all", "fp_per_image_empty", N, 3), V("reference=clean", "wearer_recall", ci=0), V("reference=clean", "precision"),
                      V("reference=random", "wearer_recall", ci=0), V("reference=random", "precision")],
    "tab:presence_main": [V(C + "no_hands", "fp_per_image_no_hands_window", N, 2), V(C + "one_wearer_hand", "wearer_recall"),
                          V(C + "one_wearer_hand", "side_error"), V(C + "bystander", "wearer_recall"),
                          V(C + "bystander", "owner_accuracy"), V(C + "distractor", "distractor_false_per_image", N, 2)],
    "tab:consistency_main": [V("all", "side_error"), V("all", "side_flips_per_100", N, 2), V("all", "dropouts_per_track", N, 2),
                             V("all", "never_matched_track_share"), V("all", "never_matched_frame_share"),
                             V("all", "cross_view_side_agreement"), V("all", "cross_view_both_correct")],
    "tab:interaction_main": [V(C + "crossing", "side_error"), V(C + "crossing", "side_flips_per_100", N, 2),
                             V(C + "hand_overlap", "wearer_recall"), V(C + "hand_overlap", "dropouts_per_track", N, 2),
                             V(C + "hand_object", "partly_hidden_recall"), V(S + "edge_cut", "wearer_recall"),
                             V(S + "edge_inout", "wearer_recall"), V("all", "small_recall")],
    "tab:appearance_main": [V(GL, "wearer_recall"), V(GL, "dropouts_per_track", N, 2), V(S + "low_light", "side_error"),
                            V(S + "low_light", "side_flips_per_100", N, 2), V(C + "walking", "wearer_recall"),
                            V(S + "fast_head", "wearer_recall")],
    "tab:conditions_heat": [V(C + "hand_overlap", "wearer_recall"), V(C + "hand_object", "partly_hidden_recall"),
                            V(S + "edge_cut", "wearer_recall"), V(S + "edge_inout", "wearer_recall"), V("all", "small_recall"),
                            V(GL, "wearer_recall"), V(C + "walking", "wearer_recall"), V(S + "fast_head", "wearer_recall"),
                            V(C + "hand_overlap", "dropouts_per_track", N, 2), V(GL, "dropouts_per_track", N, 2),
                            V(C + "crossing", "side_error"), V(S + "low_light", "side_error")],
    "tab:eventwin": [("ew", "paper:xp_crossing", "side_error", P, 1), ("ew", "paper:xp_crossing", "wearer_recall", P, 1),
                     ("ew", "paper:xp_crossing", "unmatched_per_100_frames", N, 1),
                     ("ew", "paper:xp_fast_motion", "side_error", P, 1), ("ew", "paper:xp_fast_motion", "wearer_recall", P, 1),
                     ("ew", "paper:xp_fast_motion", "unmatched_per_100_frames", N, 1)],
    "tab:pck_bench": [("skip", COMMON), ("skip", COMMON), V("all", "kp_recall@0.1", ci=1)],
    "tab:cond_det": [V(C + "no_hands", "fp_per_image_no_hands_window", N, 2), V(C + "one_wearer_hand", "wearer_recall"),
                     V(C + "one_wearer_hand", "unmatched_output_rate"), V(C + "bystander", "wearer_ap50"), V(C + "bystander", "wearer_recall"),
                     V(C + "distractor", "distractor_false_per_image", N, 2), V(C + "hand_overlap", "wearer_recall"),
                     V(C + "hand_object", "wearer_recall"), V(C + "hand_object", "partly_hidden_recall"), V(S + "edge_cut", "wearer_recall"),
                     V(S + "edge_inout", "wearer_recall"), V("all", "small_ap50"), V("all", "small_recall"), V(GL, "wearer_recall"),
                     V(S + "low_light", "wearer_recall"), V(S + "overexposed", "wearer_recall"), V(S + "low_res", "wearer_recall"),
                     V(C + "walking", "wearer_recall"), V(S + "fast_head", "wearer_recall"), V(S + "motion_blur", "wearer_recall")],
    "tab:cond_full": [V("all", "wearer_recall", ci=0), ("skip", "no wearer hands in the event window"),
                      V(C + "one_wearer_hand", "wearer_recall", ci=0), V(C + "bystander", "wearer_recall", ci=0),
                      V(C + "distractor", "wearer_recall", ci=0), V(C + "crossing", "wearer_recall", ci=0),
                      V(C + "hand_overlap", "wearer_recall", ci=0), V(C + "hand_object", "wearer_recall", ci=0),
                      V(C + "frame_boundary", "wearer_recall", ci=0), V("all", "small_recall", ci=0), V(GL, "wearer_recall", ci=0),
                      V(C + "low_quality", "wearer_recall", ci=0), V(C + "walking", "wearer_recall", ci=0),
                      V(C + "fast_motion", "wearer_recall", ci=0)],
    "tab:cond_sub_ci": [V(C + "hand_object", "partly_hidden_recall", ci=0)] + [V(S + s, "wearer_recall", ci=0) for s in (
        "edge_cut", "edge_inout", "low_light", "overexposed", "low_res", "fast_head", "motion_blur")],
    "tab:detroster_more": [V("all", "all_hand_ap50"), V("source=xperience10m", "wearer_recall"), V("source=ropedia", "wearer_recall"),
                           V("all", "id_switches_per_100", N, 2)],
    "tab:owner": [("owner_label",), V("all", "owner_accuracy", ci=1), V("all", "owner_o2w", ci=1), V(C + "bystander", "owner_accuracy", ci=1),
                  V(C + "bystander", "owner_o2w", ci=1)],
    "tab:matchrule": [V("all", "wearer_recall", variant=v) for v in ("main", "iou30", "centre")]
                     + [V("all", "precision", variant=v) for v in ("main", "iou30", "centre")]
                     + [V("all", "unmatched_output_rate", variant=v) for v in ("main", "iou30", "centre")]
                     + [V("all", "dropouts_per_track", N, 2, variant=v) for v in ("main", "iou30", "centre")],
    "tab:trackcov": [V("all", "wearer_recall", ci=1), V("all", "never_matched_track_share", ci=1), V("all", "never_matched_frame_share"),
                     V("all", "lead_in_share"), V("all", "trailing_share"), V("all", "internal_gap_share"),
                     V("all", "dropouts_per_track", N, 2), ("skip", GAPS), ("skip", GAPS), ("skip", GAPS)],
    "tab:unmatched": [V("all", "unmatched_per_100_frames", 0.01, 3), ("skip", DIAG), ("skip", DIAG), ("skip", DIAG), ("skip", DIAG),
                      V("all", "unmatched_output_rate", ci=1), ("skip", DIAG), ("skip", DIAG), ("skip", DIAG),
                      V("source=ropedia", "unmatched_output_rate", ci=1)],
    "tab:sizerecall": [V(f"source={s}", f"size_recall/{b}") for s in ("xperience10m", "ropedia")
                       for b in ("<4.5", "4.5-8", "8-12", "12-16", "16-24", ">=24")],
}
BLOCK_SPECS = {   # tab:cond_cons: one block per measure, columns = groups
    "tab:cond_cons": {
        "groups": ["all", C + "one_wearer_hand", C + "bystander", C + "distractor", C + "crossing", C + "hand_overlap", C + "hand_object",
                   S + "edge_cut", S + "edge_inout", GL, S + "low_light", S + "overexposed", S + "low_res", C + "walking", S + "fast_head",
                   S + "motion_blur"],
        "blocks": {"a": ("side_error", P, 1), "b": ("side_flips_per_100", N, 2), "c": ("dropouts_per_track", N, 2),
                   "d": ("cross_view_side_agreement", P, 1), "e": ("cross_view_both_correct", P, 1)}},
}


# ---------------------------------------------------------------------------------------------------------------------
def unzip_baselines(zdir: str, runs: str):
    os.makedirs(runs, exist_ok=True)
    for z in sorted(glob.glob(os.path.join(zdir, "*.zip"))):
        name = os.path.splitext(os.path.basename(z))[0]
        if os.path.exists(os.path.join(runs, name, "system.json")):
            continue
        with zipfile.ZipFile(z) as f:
            top = {m.split("/")[0] for m in f.namelist()}
            f.extractall(runs if top == {name} else os.path.join(runs, name))
        print("unzipped", name, flush=True)


def has_right_view(run: str) -> bool:
    for p in sorted(glob.glob(os.path.join(run, "*.json")))[:200]:
        if os.path.basename(p) in ("system.json", "results.json"):
            continue
        if json.load(open(p)).get("right") is not None:
            return True
    return False


def score_all(data: str, runs: str, out: str, workers: int, boot: int):
    meta = load_metadata(data)
    eg = extra_groups(meta)
    os.makedirs(out, exist_ok=True)
    for run in sorted(glob.glob(os.path.join(runs, "*", "system.json"))):
        run = os.path.dirname(run)
        name = os.path.basename(run)
        views = ("left", "right") if has_right_view(run) else ("left",)
        jobs = [("main", dict(views=views, n_boot=boot)), ("iou30", dict(criterion="iou30", n_boot=0)),
                ("centre", dict(criterion="centre", n_boot=0)), ("event", dict(window="event", n_boot=0))]
        for variant, kw in jobs:
            path = os.path.join(out, f"{name}__{variant}.json")
            if os.path.exists(path):
                continue
            rep = evaluate(data, run, workers=workers, extra_groups=eg, **kw)
            json.dump(rep, open(path, "w"))
            print(f"scored {name} {variant} views={kw.get('views', ('left',))}", flush=True)


# ---------------------------------------------------------------------------------------------------------------------
def load_scores(out: str) -> dict:
    """{system name: {variant: report}}"""
    res = {}
    for p in glob.glob(os.path.join(out, "*__*.json")):
        variant = os.path.basename(p).rsplit("__", 1)[1][:-5]
        r = json.load(open(p))
        res.setdefault(r["system"]["name"], {})[variant] = r
    return res


def value(rep: dict, group: str, key: str, view: str = "left"):
    g = rep["views"].get(view, {}).get("groups", {}).get(group)
    if g is None:
        return None, None
    if key == "owner_o2w":            # other-person hands output as wearer; output share when the system makes no owner claim
        k = "others_as_wearer" if g.get("others_as_wearer") is not None else "others_output_share"
        return g.get(k), g.get("ci95", {}).get(k)
    if "/" in key:
        a, b = key.split("/")
        return (g.get(a) or {}).get(b), None
    return g.get(key), g.get("ci95", {}).get(key)


def fmt(v, scale, dec):
    return "n/a" if v is None else f"{v * scale:.{dec}f}"


def cell(spec, R: dict) -> str | None:
    """Reproduced cell string, or None when the cell is not covered."""
    kind = spec[0]
    if kind == "skip":
        return None
    if kind == "owner_label":
        return {"probability": "output", "wearer_only": "implied", "none": "none"}[R["main"]["system"]["outputs"]["owner"]]
    if kind == "ew":
        _, group, key, scale, dec = spec
        return f"{fmt(value(R['event'], group, key)[0], scale, dec)} ({fmt(value(R['main'], group, key)[0], scale, dec)})"
    _, variant, group, key, scale, dec, ci = spec
    v, iv = value(R[variant], group, key)
    s = fmt(v, scale, dec)
    if ci is not None and v is not None and iv:
        s += f" [{iv[0] * scale:.{ci}f},{iv[1] * scale:.{ci}f}]"
    return s


def _split(c: str):
    """'86.1 [85,87]' -> ('86.1', (85.0, 87.0), 0 decimals); no interval -> (c, None, None)."""
    if " [" not in c:
        return c, None, None
    v, iv = c.split(" [", 1)
    lo, hi = iv.rstrip("]").split(",")
    return v, (float(lo), float(hi)), len(lo.split(".")[1]) if "." in lo else 0


def same(paper: str, mine: str) -> str:
    """'match', 'interval' (same point value, interval within resampling noise) or 'differ'.

    Intervals resample recording sessions in sorted session-id order; the released ids are salted hashes, so the same seeded
    draws pick different sessions than in the paper's run. Endpoints therefore agree only up to resampling noise: within one
    unit of the last printed digit or 15 % of the interval width."""
    if paper == mine or (paper in ("--", "n/a") and mine.split(" ")[0] == "n/a"):
        return "match"
    pv, piv, dec = _split(paper)
    mv, miv, _ = _split(mine)
    if pv != mv or piv is None or miv is None:
        return "differ"
    tol = max(10 ** -dec, 0.15 * (piv[1] - piv[0])) + 1e-9
    return "interval" if abs(piv[0] - miv[0]) <= tol and abs(piv[1] - miv[1]) <= tol else "differ"


def compare(out: str, values: dict) -> int:
    scores = load_scores(out)
    lines = ["# Paper tables vs reproduced values\n", f"Paper commit: {values.get('paper_commit')}. One row per cell that differs or is "
             "not covered; matching cells are counted only.\n"]
    summary = []
    total = {"match": 0, "interval": 0, "differ": 0, "not covered": 0, "no run": 0}
    for label, tab in values["tables"].items():
        cols = tab["columns"]
        cnt = {"match": 0, "interval": 0, "differ": 0, "not covered": 0, "no run": 0}
        rows_md = []
        if "blocks" in tab:
            bs = BLOCK_SPECS[label]
            items = [(f"({b}) {name}", name, [V(gr, bs["blocks"][b][0], bs["blocks"][b][1], bs["blocks"][b][2]) for gr in bs["groups"]], cells)
                     for b, rows in tab["blocks"].items() for name, cells in rows.items()]
        else:
            items = [(name, name, SPECS[label], cells) for name, cells in tab["rows"].items()]
        for row_label, name, specs, cells in items:
            R = scores.get(name)
            for col, spec, paper in zip(cols, specs, cells):
                if R is None:
                    cnt["no run"] += 1
                    continue
                mine = cell(spec, R)
                if mine is None:
                    cnt["not covered"] += 1
                    rows_md.append(f"| {row_label} | {col} | {paper} | not covered ({spec[1]}) |")
                else:
                    verdict = same(paper, mine)
                    cnt[verdict] += 1
                    if verdict == "interval":
                        rows_md.append(f"| {row_label} | {col} | {paper} | {mine} (interval: resampling noise) |")
                    elif verdict == "differ":
                        rows_md.append(f"| {row_label} | {col} | {paper} | **{mine}** |")
        for k in total:
            total[k] += cnt[k]
        summary.append(f"{label:22s} match {cnt['match']:4d}   interval noise {cnt['interval']:3d}   differ {cnt['differ']:3d}   "
                       f"not covered {cnt['not covered']:3d}" + (f"   no run {cnt['no run']}" if cnt["no run"] else ""))
        lines += [f"\n## {label}: {cnt['match']} match, {cnt['interval']} interval noise, {cnt['differ']} differ, "
                  f"{cnt['not covered']} not covered\n"]
        if rows_md:
            lines += ["| System | Column | Paper | Reproduced |", "|---|---|---|---|"] + rows_md
    summary.append(f"{'TOTAL':22s} match {total['match']:4d}   interval noise {total['interval']:3d}   differ {total['differ']:3d}   "
                   f"not covered {total['not covered']:3d}" + (f"   no run {total['no run']}" if total["no run"] else ""))
    open(os.path.join(out, "comparison.md"), "w").write("\n".join(lines) + "\n")
    print("\n".join(summary))
    print(f"\ndetails: {os.path.join(out, 'comparison.md')}")
    return total["differ"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True, help="benchmark root (metadata/ and clips/)")
    ap.add_argument("--baselines", default=None, help="folder of baseline zips (default: <data>/baselines)")
    ap.add_argument("--runs", default=None, help="folder of unzipped runs (default: <out>/runs)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--values", default=os.path.join(HERE, "paper_values.json"))
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--compare-only", action="store_true")
    a = ap.parse_args(argv)
    runs = a.runs or os.path.join(a.out, "runs")
    scores = os.path.join(a.out, "scores")
    if not a.compare_only:
        if a.runs is None:
            unzip_baselines(a.baselines or os.path.join(a.data, "baselines"), runs)
        score_all(a.data, runs, scores, a.workers, a.boot)
    n_diff = compare(scores, json.load(open(a.values)))
    sys.exit(1 if n_diff else 0)


if __name__ == "__main__":
    main()
