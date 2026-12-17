"""Step 4: score the AI's tags against my hand-tagged ground truth.

For each clip, run and KPI, an AI tag counts as correct (a true positive) if there is a
ground-truth event of the same KPI within +/- TOLERANCE seconds that has not already been
matched. Unmatched AI tags are false positives (the AI saw something that didn't happen);
unmatched ground-truth events are false negatives (the AI missed it).

  precision = correct tags / all AI tags        -> "when the AI says it happened, how often is it right?"
  recall    = correct tags / real events        -> "of the things that happened, how many did it catch?"
  F1        = balance of the two

Reads:   data/ground_truth/ground_truth.csv
         outputs/tags/<mode>/<clip>_run<n>.csv   (from tag_video.py)
         data/prior_runs/*.csv                   (earlier web-app runs, optional)
Writes:  outputs/eval/*.csv

Run:  python src/evaluate.py            (default tolerance 3 seconds)
      python src/evaluate.py --tolerance 2
"""
import argparse
from itertools import combinations

import pandas as pd

from common import GROUND_TRUTH, GT_EXPANSION, OUTPUTS, ROOT, SCORED_KPIS, to_seconds


def load_ground_truth():
    gt = pd.read_csv(GROUND_TRUTH, dtype=str).dropna(subset=["clip", "time", "event"])
    gt["event"] = gt["event"].str.strip().str.lower()
    bad = gt[~gt["event"].isin(GT_EXPANSION)]
    if len(bad):
        raise SystemExit(f"Unknown event names in ground truth: {bad['event'].unique()}. Use: {list(GT_EXPANSION)}")
    rows = []
    for _, r in gt.iterrows():
        for kpi in GT_EXPANSION[r["event"]]:
            rows.append({"clip": r["clip"].strip(), "seconds": to_seconds(r["time"]),
                         "time": r["time"], "team": r.get("team", ""), "kpi": kpi})
    return pd.DataFrame(rows)


def load_ai_tags():
    files = list((OUTPUTS / "tags").glob("*/*.csv")) + list((ROOT / "data" / "prior_runs").glob("*.csv"))
    if not files:
        raise SystemExit("No AI tag files found. Run tag_video.py first.")
    ai = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    ai["source"] = ai["mode"]           # "video", "frames", or e.g. "gemini_webapp"
    ai["seconds"] = ai["timestamp"].map(to_seconds)
    ai["confidence"] = ai["confidence"].str.lower()
    return ai[ai["kpi"].isin(SCORED_KPIS)]


def match(ai_times, gt_times, tol):
    """Pair AI and ground-truth timestamps, closest pairs first, each used at most once.
    Returns a list of (ai_index, gt_index) pairs."""
    candidates = sorted(
        (abs(a - g), i, j) for i, a in enumerate(ai_times) for j, g in enumerate(gt_times) if abs(a - g) <= tol)
    used_ai, used_gt, pairs = set(), set(), []
    for _, i, j in candidates:
        if i not in used_ai and j not in used_gt:
            used_ai.add(i); used_gt.add(j); pairs.append((i, j))
    return pairs


def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else float("nan")
    r = tp / (tp + fn) if tp + fn else float("nan")
    f = 2 * p * r / (p + r) if p + r else float("nan")
    return round(p, 3), round(r, 3), round(f, 3)


def main(tol):
    gt, ai = load_ground_truth(), load_ai_tags()
    ai = ai[ai["clip"].isin(gt["clip"].unique())]  # only clips I hand-tagged can be scored
    out = OUTPUTS / "eval"
    out.mkdir(parents=True, exist_ok=True)

    scored = []   # one row per AI tag or missed ground-truth event
    for (source, clip, run), tags in ai.groupby(["source", "clip", "run"]):
        for kpi in SCORED_KPIS:
            a = tags[tags["kpi"] == kpi].reset_index(drop=True)
            g = gt[(gt["clip"] == clip) & (gt["kpi"] == kpi)].reset_index(drop=True)
            pairs = dict(match(list(a["seconds"]), list(g["seconds"]), tol))
            matched_gt = set(pairs.values())
            for i, row in a.iterrows():
                j = pairs.get(i)
                scored.append({"source": source, "clip": clip, "run": run, "kpi": kpi,
                               "ai_time": row["timestamp"], "gt_time": g.loc[j, "time"] if j is not None else "",
                               "seconds": row["seconds"], "status": "TP" if j is not None else "FP",
                               "confidence": row["confidence"], "team": row["team"], "note": row["note"]})
            for j, row in g.iterrows():
                if j not in matched_gt:
                    scored.append({"source": source, "clip": clip, "run": run, "kpi": kpi,
                                   "ai_time": "", "gt_time": row["time"], "seconds": row["seconds"],
                                   "status": "FN", "confidence": "", "team": row["team"], "note": "missed by AI"})
    scored = pd.DataFrame(scored)
    scored.to_csv(out / "events_scored.csv", index=False)

    # Accuracy per KPI, pooled over clips and runs
    rows = []
    for (source, kpi), s in scored.groupby(["source", "kpi"]):
        tp, fp, fn = (s.status == "TP").sum(), (s.status == "FP").sum(), (s.status == "FN").sum()
        runs = s.groupby(["clip", "run"]).ngroups
        p, r, f = prf(tp, fp, fn)
        rows.append({"source": source, "kpi": kpi, "clip_runs": runs, "TP": tp, "FP": fp, "FN": fn,
                     "precision": p, "recall": r, "f1": f})
    by_kpi = pd.DataFrame(rows)
    totals = scored.groupby("source").status.value_counts().unstack(fill_value=0)
    for source, t in totals.iterrows():
        p, r, f = prf(t.get("TP", 0), t.get("FP", 0), t.get("FN", 0))
        by_kpi.loc[len(by_kpi)] = {"source": source, "kpi": "ALL", "clip_runs": "", "TP": t.get("TP", 0),
                                   "FP": t.get("FP", 0), "FN": t.get("FN", 0), "precision": p, "recall": r, "f1": f}
    by_kpi.to_csv(out / "metrics_by_kpi.csv", index=False)

    # Is "high confidence" really more accurate than "medium"?
    tags = scored[scored.status != "FN"]
    conf = (tags.groupby(["source", "confidence"]).status
            .agg(tags="count", correct=lambda s: (s == "TP").sum()).reset_index())
    conf["precision"] = (conf["correct"] / conf["tags"]).round(3)
    conf.to_csv(out / "metrics_by_confidence.csv", index=False)

    # Counts per run vs the true count (what a coach would see in a spreadsheet)
    ai_counts = tags.groupby(["source", "clip", "run", "kpi"]).size().rename("ai_count")
    gt_counts = gt.groupby(["clip", "kpi"]).size().rename("true_count")
    counts = ai_counts.reset_index().merge(gt_counts.reset_index(), on=["clip", "kpi"], how="outer")
    counts["ai_count"] = counts["ai_count"].fillna(0).astype(int)
    counts.to_csv(out / "counts_by_run.csv", index=False)

    # Consistency: run the same clip twice, how many tags agree?
    cons = []
    for (source, clip), s in ai.groupby(["source", "clip"]):
        runs = sorted(s["run"].unique())
        for r1, r2 in combinations(runs, 2):
            for kpi in SCORED_KPIS:
                a = list(s[(s.run == r1) & (s.kpi == kpi)].seconds)
                b = list(s[(s.run == r2) & (s.kpi == kpi)].seconds)
                if not a and not b:
                    continue
                m = len(match(a, b, tol))
                cons.append({"source": source, "clip": clip, "runs": f"{r1}v{r2}", "kpi": kpi,
                             "tags_a": len(a), "tags_b": len(b), "agree": m,
                             "agreement": round(m / (len(a) + len(b) - m), 3)})
    pd.DataFrame(cons).to_csv(out / "consistency.csv", index=False)

    # Confusions: when a tag is wrong, what really happened at that moment?
    # e.g. the AI says "save" but my ground truth has a goal 1 second away.
    real_events = pd.read_csv(GROUND_TRUTH, dtype=str).dropna(subset=["clip", "time", "event"])
    real_events["seconds"] = real_events["time"].map(to_seconds)
    real_events["event"] = real_events["event"].str.strip().str.lower()
    conf_rows = []
    for _, t in scored[scored.status == "FP"].iterrows():
        near = real_events[(real_events["clip"] == t["clip"]) & ((real_events["seconds"] - t["seconds"]).abs() <= tol)]
        actual = near.loc[(near["seconds"] - t["seconds"]).abs().idxmin(), "event"] if len(near) else "nothing"
        conf_rows.append({"source": t["source"], "ai_said": t["kpi"], "actually": actual})
    confusions = pd.DataFrame(conf_rows).value_counts().rename("tags").reset_index() if conf_rows else pd.DataFrame()
    confusions.to_csv(out / "confusions.csv", index=False)

    print(f"Tolerance: +/-{tol}s. Ground truth: {gt["clip"].nunique()} clip(s), {len(gt)} KPI events.\n")
    print(by_kpi.to_string(index=False))
    print("\nPrecision by confidence level:\n" + conf.to_string(index=False))
    if cons:
        c = pd.DataFrame(cons).groupby("source").agreement.mean().round(3)
        print("\nRun-to-run agreement (1 = identical tags):\n" + c.to_string())
    print(f"\nSaved tables to {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tolerance", type=float, default=3.0, help="seconds an AI timestamp may be off by")
    main(ap.parse_args().tolerance)
