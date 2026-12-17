"""Step 5: make the figures for the report from the evaluation tables.

Charts (no video needed):
  fig_timeline_<clip>.png     every AI tag vs the real events, run by run
  fig_accuracy_by_kpi.png     precision and recall per KPI, video vs frames
  fig_confidence.png          is "high confidence" more accurate than "medium"?
  fig_counts_<clip>.png       true count vs what each run reported

Annotated frames (needs the videos in the videos folder):
  python src/make_figures.py --annotate 4
      saves the frame at up to 4 wrong tags and 4 correct tags, with the AI's claim written on it
  python src/make_figures.py --camera SSG@00:30 "C&F behind goal@01:10"
      saves the frames side by side to compare camera setups

Run:  python src/make_figures.py
"""
import argparse
import textwrap

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from common import OUTPUTS, SCORED_KPIS, find_video, to_mmss, to_seconds

EVAL, FIGS = OUTPUTS / "eval", OUTPUTS / "figures"
# Colors: one per input source (fixed order), plus status colors for right/wrong.
SOURCE_COLORS = {"video": "#257de0", "frames": "#f47230", "gemini_webapp": "#00b894", "video_high": "#f2a600"}
GOOD, BAD, MISSED, INK, INK2, GRID = "#0aac23", "#dc3c3d", "#8c8c8c", "#191919", "#666666", "#e7e7e7"
LABELS = {"shot": "Shot", "shot_on_target": "Shot on target", "goal": "Goal", "save": "Save", "turnover": "Turnover"}

plt.rcParams.update({"font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False,
                     "axes.spines.right": False, "figure.dpi": 200})


def color_for(source):
    return SOURCE_COLORS.get(source, "#6a4ce2")


def timeline(scored):
    """One figure per clip: rows = KPI x (truth + each run); green dot = correct, red x = wrong, gray ring = missed."""
    for clip, s in scored.groupby("clip"):
        runs = s[["source", "run"]].drop_duplicates().sort_values(["source", "run"]).values.tolist()
        fig, ax = plt.subplots(figsize=(10, 0.22 * len(SCORED_KPIS) * (len(runs) + 1.5) + 1.6))
        yticks, ylabels, y = [], [], 0
        for kpi in SCORED_KPIS:
            truth = s[(s.kpi == kpi) & (s.status != "FP")].drop_duplicates("gt_time")
            ax.scatter(truth["gt_time"].map(to_seconds), [y] * len(truth), marker="|", s=160, color=INK, lw=2)
            yticks.append(y); ylabels.append(f"{LABELS[kpi]}: truth"); y -= 1
            for source, run in runs:
                r = s[(s.kpi == kpi) & (s.source == source) & (s.run == run)]
                tp, fp, fn = r[r.status == "TP"], r[r.status == "FP"], r[r.status == "FN"]
                ax.scatter(tp.seconds, [y] * len(tp), color=GOOD, s=36, zorder=3, edgecolor="white", lw=1)
                ax.scatter(fp.seconds, [y] * len(fp), color=BAD, marker="x", s=40, lw=2, zorder=3)
                ax.scatter(fn.seconds, [y] * len(fn), facecolor="none", edgecolor=MISSED, s=36, lw=1.5, zorder=3)
                yticks.append(y); ylabels.append(f"    {source} run {run}"); y -= 1
            ax.axhline(y + 0.5, color=GRID, lw=1)
            y -= 0.5
        ax.set_yticks(yticks, ylabels, fontsize=8)
        xmax = s.seconds.max() + 5
        ticks = np.arange(0, xmax, 30)
        ax.set_xticks(ticks, [to_mmss(t) for t in ticks])
        ax.set_xlim(-3, xmax)
        ax.set_xlabel("Video time")
        ax.scatter([], [], marker="|", color=INK, s=80, label="Real event (my hand tags)")
        ax.scatter([], [], color=GOOD, s=36, label="AI tag, correct")
        ax.scatter([], [], color=BAD, marker="x", s=40, label="AI tag, wrong (nothing there)")
        ax.scatter([], [], facecolor="none", edgecolor=MISSED, s=36, label="Real event the AI missed")
        ax.set_ylim(y + 0.3, 0.7)
        ax.set_title(f"{clip}: AI tags compared with what actually happened", loc="left", color=INK)
        fig.legend(loc="lower center", ncol=4, frameon=False, fontsize=8)
        fig.tight_layout(rect=(0, 0.05, 1, 1))
        fig.savefig(FIGS / f"fig_timeline_{clip}.png")
        plt.close(fig)


def accuracy_by_kpi(by_kpi):
    sources = list(by_kpi.source.unique())
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.6), sharey=True)
    kpis = SCORED_KPIS + ["ALL"]
    x = np.arange(len(kpis))
    w = 0.8 / len(sources)
    for ax, metric, title in [(axes[0], "precision", "Precision: when the AI tags it, is it real?"),
                              (axes[1], "recall", "Recall: of real events, how many did it catch?")]:
        for i, src in enumerate(sources):
            d = by_kpi[by_kpi.source == src].set_index("kpi").reindex(kpis)
            vals = d[metric].fillna(0).values
            bars = ax.bar(x + (i - (len(sources) - 1) / 2) * w, vals, w * 0.9, color=color_for(src), label=src)
            for b, v, k in zip(bars, d[metric].values, kpis):
                if k == "ALL" and not np.isnan(v):  # label only the overall score; the table has the rest
                    ax.text(b.get_x() + b.get_width() / 2, v + 0.02, f"{v:.0%}", ha="center", fontsize=7, color=INK2)
        ax.set_xticks(x, [LABELS.get(k, "All KPIs") for k in kpis], rotation=30, ha="right")
        ax.set_ylim(0, 1.1)
        ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
        ax.grid(axis="y", color=GRID, lw=0.6)
        ax.set_axisbelow(True)
        ax.set_title(title, loc="left", fontsize=10, color=INK)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=len(sources), frameon=False, fontsize=8, title="Input")
    fig.tight_layout(rect=(0, 0.1, 1, 1))
    fig.savefig(FIGS / "fig_accuracy_by_kpi.png")
    plt.close(fig)


def confidence(conf):
    order = ["high", "medium", "low"]
    sources = list(conf.source.unique())
    fig, ax = plt.subplots(figsize=(6, 3.2))
    x = np.arange(len(order))
    w = 0.8 / len(sources)
    for i, src in enumerate(sources):
        d = conf[conf.source == src].set_index("confidence").reindex(order)
        bars = ax.bar(x + (i - (len(sources) - 1) / 2) * w, d.precision.fillna(0), w * 0.9, color=color_for(src), label=src)
        for b, p, n in zip(bars, d.precision, d.tags):
            if not np.isnan(n):
                ax.text(b.get_x() + b.get_width() / 2, (0 if np.isnan(p) else p) + 0.02,
                        f"{p:.0%}\n(n={int(n)})", ha="center", fontsize=7, color=INK2)
    ax.set_xticks(x, ["High", "Medium", "Low"])
    ax.set_xlabel("Confidence the AI gave its tag")
    ax.set_ylim(0, 1.2)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_ylabel("Share of tags that were correct")
    ax.grid(axis="y", color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=8, title="Input", title_fontsize=8, loc="upper right", ncol=len(sources))
    ax.set_title("Does the AI's confidence rating mean anything?", loc="left", fontsize=10, color=INK)
    fig.tight_layout()
    fig.savefig(FIGS / "fig_confidence.png")
    plt.close(fig)


def counts(cnt):
    for clip, c in cnt.groupby("clip"):
        fig, ax = plt.subplots(figsize=(7, 3.2))
        x = np.arange(len(SCORED_KPIS))
        truth = c.drop_duplicates("kpi").set_index("kpi").reindex(SCORED_KPIS).true_count.fillna(0)
        ax.bar(x, truth, 0.6, color=GRID, edgecolor=INK2, lw=0.8, label="True count")
        sources = [s for s in c.source.dropna().unique()]
        for i, src in enumerate(sources):
            d = c[c.source == src]
            for j, kpi in enumerate(SCORED_KPIS):
                v = d[d.kpi == kpi].ai_count.values
                offset = (i - (len(sources) - 1) / 2) * 0.18
                ax.scatter([j + offset] * len(v), v, color=color_for(src), s=40, zorder=3,
                           edgecolor="white", lw=1, label=src if j == 0 else None)
        ax.set_xticks(x, [LABELS[k] for k in SCORED_KPIS])
        ax.set_ylabel("Count in clip")
        ax.grid(axis="y", color=GRID, lw=0.6)
        ax.set_axisbelow(True)
        ax.legend(frameon=False, fontsize=8, title="Each dot = one run", title_fontsize=8)
        ax.set_title(f"{clip}: count reported by each run vs the true count", loc="left", fontsize=10, color=INK)
        fig.tight_layout()
        fig.savefig(FIGS / f"fig_counts_{clip}.png")
        plt.close(fig)


# ---- Annotated video frames ----
def grab_frame(clip, seconds):
    cap = cv2.VideoCapture(str(find_video(clip)))
    cap.set(cv2.CAP_PROP_POS_MSEC, seconds * 1000)
    ok, frame = cap.read()
    cap.release()
    if not ok:
        raise RuntimeError(f"Could not read {clip} at {to_mmss(seconds)}")
    return frame


def banner(frame, lines, bgr):
    """Write text lines on a colored strip across the top of the frame."""
    h, w = frame.shape[:2]
    scale = w / 1280
    line_h = int(34 * scale)
    out = cv2.copyMakeBorder(frame, line_h * len(lines) + int(12 * scale), 0, 0, 0, cv2.BORDER_CONSTANT, value=bgr)
    for i, text in enumerate(lines):
        cv2.putText(out, text, (int(12 * scale), int((i + 1) * line_h)), cv2.FONT_HERSHEY_SIMPLEX,
                    0.8 * scale, (255, 255, 255), max(1, int(2 * scale)), cv2.LINE_AA)
    return out


def annotate(scored, n):
    out = FIGS / "frames"
    out.mkdir(parents=True, exist_ok=True)
    tags = scored[scored.status.isin(["TP", "FP"]) & (scored.source == "video")]
    tags = tags.drop_duplicates(["clip", "kpi", "ai_time"])
    picks = pd.concat([tags[tags.status == "FP"].head(n), tags[tags.status == "TP"].head(n)])
    for _, t in picks.iterrows():
        frame = grab_frame(t["clip"], t.seconds)
        wrong = t.status == "FP"
        lines = [f"{t["clip"]} {t.ai_time} | AI tag: {LABELS[t.kpi]} ({t.confidence} confidence)",
                 "WRONG: no such event within the time window" if wrong else f"CORRECT: matches my tag at {t.gt_time}"]
        lines += textwrap.wrap(f'AI note: "{t.note}"', 95)[:2]
        img = banner(frame, lines, (61, 60, 220) if wrong else (35, 172, 10))  # BGR of BAD / GOOD
        name = f"{t.status}_{t["clip"]}_{t.ai_time.replace(':', '')}_{t.kpi}.jpg"
        cv2.imwrite(str(out / name), img)
        print("  saved", name)


def camera(specs):
    """Side-by-side frames, e.g. SSG@00:30 'C&F behind goal@01:10'."""
    imgs = []
    for spec in specs:
        clip, t = spec.rsplit("@", 1)
        f = grab_frame(clip, to_seconds(t))
        h, w = f.shape[:2]
        f = cv2.resize(f, (960, int(h * 960 / w)))
        imgs.append(banner(f, [f"{clip} at {t}  ({w}x{h})"], (40, 40, 40)))
    height = max(i.shape[0] for i in imgs)
    imgs = [cv2.copyMakeBorder(i, 0, height - i.shape[0], 0, 8, cv2.BORDER_CONSTANT, value=(255, 255, 255)) for i in imgs]
    (FIGS / "frames").mkdir(parents=True, exist_ok=True)
    path = FIGS / "frames" / "camera_comparison.jpg"
    cv2.imwrite(str(path), np.hstack(imgs))
    print("  saved", path.name)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--annotate", type=int, default=0, help="save N wrong and N correct tagged frames")
    ap.add_argument("--camera", nargs="+", help="CLIP@MM:SS frames to place side by side")
    args = ap.parse_args()
    FIGS.mkdir(parents=True, exist_ok=True)

    scored = pd.read_csv(EVAL / "events_scored.csv", dtype={"ai_time": str, "gt_time": str}).fillna({"ai_time": "", "gt_time": ""})
    timeline(scored)
    accuracy_by_kpi(pd.read_csv(EVAL / "metrics_by_kpi.csv"))
    confidence(pd.read_csv(EVAL / "metrics_by_confidence.csv"))
    counts(pd.read_csv(EVAL / "counts_by_run.csv"))
    print(f"Charts saved to {FIGS}")
    if args.annotate:
        annotate(scored, args.annotate)
    if args.camera:
        camera(args.camera)
