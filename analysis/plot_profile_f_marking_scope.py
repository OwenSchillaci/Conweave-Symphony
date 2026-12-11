"""Plot mark-time queue demand in matched Profile F replays."""
import argparse
import csv
import json
from pathlib import Path

from analysis.plot_final_evaluation_redesign import STYLE
import matplotlib.pyplot as plt
import numpy as np

from analysis.common.profile_f_metrics import records, write_csv

SCENARIOS = dict(clean="Clean", hotspot="Hotspot", skew="Rank skew", both="Both")
MODE = "conweave-symphony"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="output directory, also containing replays by default")
    parser.add_argument("--counts", type=Path, help="render from saved plotted-marking-scope.csv")
    args = parser.parse_args()
    if args.counts:
        with args.counts.open(newline="") as stream:
            rows = list(csv.DictReader(stream))
        if [r["scenario"] for r in rows] != list(SCENARIOS):
            parser.error("expected the four Profile F scenarios in order")
        for row in rows:
            for field in ("earlier_queued_pct", "no_earlier_queued_pct"):
                row[field] = float(row[field])
        args.output.mkdir(parents=True, exist_ok=True)
        write_csv(args.output/"plotted-marking-scope.csv", rows)
        render_marking_scope(rows, args.output)
        return

    rows = []
    for scenario, label in SCENARIOS.items():
        folder = args.output/"replays"/scenario/MODE
        earlier = total = 0
        for _, event in records(folder/"collective.log", {"SYMPHONY_MARK_QUEUE"}):
            queued = event["queued_steps"]
            earlier += queued != "-" and any(
                int(step.split(":")[0]) < event["step"] for step in queued.split(",")
            )
            total += 1
        summary = json.loads((folder/"summary.json").read_text())
        if not total or total != summary["symphony_marks"]:
            raise ValueError(f"incomplete mark snapshots for {folder}")
        rows.append(dict(scenario=scenario, label=label, chunk_bytes=summary["chunk"],
                         seed=summary["seed"], treatment=MODE, alpha_interval_us=1,
                         total_marks=total, earlier_queued=earlier, no_earlier_queued=total-earlier,
                         earlier_queued_pct=100*earlier/total, no_earlier_queued_pct=100*(total-earlier)/total))
    write_csv(args.output/"plotted-marking-scope.csv", rows)

    render_marking_scope(rows, args.output)


def render_marking_scope(rows, output):
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(6.6, 3.45))
        fig.subplots_adjust(left=.13, right=.985, bottom=.14, top=.79)
        ax.spines[["top", "right"]].set_visible(False)
        x = np.arange(len(rows))
        lower = [r["earlier_queued_pct"] for r in rows]
        upper = [r["no_earlier_queued_pct"] for r in rows]
        ax.bar(x, lower, .54, color="#00796b", label="Earlier step queued")
        ax.bar(x, upper, .54, bottom=lower, color="#64748b", label="No earlier step queued")
        for j, (a, b) in enumerate(zip(lower, upper)):
            if a >= 6:
                ax.text(j,a/2,f"{a:.1f}%",color="white",ha="center",va="center")
            if b >= 6:
                ax.text(j,a+b/2,f"{b:.1f}%",color="white",ha="center",va="center")
        ax.set(xticks=x, xticklabels=[r["label"] for r in rows], ylim=(0, 100),
               ylabel="Fraction of marks (%)")
        ax.set_yticks([0,25,50,75,100])
        fig.suptitle("Symphony Marking Locality", fontsize=13, y=.97)
        ax.legend(loc="lower center", bbox_to_anchor=(.5, 1.015),
                  ncol=2, columnspacing=1.25, borderaxespad=0, frameon=False)
        for ext in ("pdf","png"):
            fig.savefig(output/f"marking-scope.{ext}",dpi=350)
        plt.close(fig)


if __name__ == "__main__":
    main()
