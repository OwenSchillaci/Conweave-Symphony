"""Render the main five-treatment Profile F comparison at both RNIC cadences."""

import argparse
import csv
from pathlib import Path

from analysis.plot_final_evaluation_redesign import STYLE
import matplotlib.pyplot as plt
import numpy as np

from analysis.common.paired_metrics import median_bootstrap_interval
from analysis.common.profile_f_metrics import write_csv


SCENARIOS = dict(clean="Clean", hotspot="Hotspot", skew="Rank skew", both="Both")
TREATMENTS = {
    "dcqcn": "ECMP + DCQCN",
    "symphony": "ECMP + Symphony",
    "conweave": "ConWeave",
    "conweave-symphony": "ConWeave + Symphony",
    "conweave-symphony-egress": "ConWeave + egress-aware Symphony",
}
COLORS = ("#737373", "#D55E00", "#0072B2", "#CC79A7", "#009E73")
ALL_TREATMENTS = {
    **TREATMENTS,
    "conweave-symphony-separated": "CW + Symphony · separated",
    "conweave-symphony-egress-separated": "CW + egress gate · separated",
    "conweave-symphony-egress-alpha": "CW + local alpha · shared",
    "conweave-symphony-egress-alpha-separated": "CW + local alpha · separated",
    "symphony-egress-alpha": "ECMP + local alpha",
}
ALL_ORDER = (
    "dcqcn", "symphony", "symphony-egress-alpha", "conweave",
    "conweave-symphony", "conweave-symphony-separated",
    "conweave-symphony-egress", "conweave-symphony-egress-separated",
    "conweave-symphony-egress-alpha", "conweave-symphony-egress-alpha-separated",
)
ALL_LABELS = {
    **ALL_TREATMENTS,
    "conweave-symphony": "CW + Symphony · shared",
    "conweave-symphony-egress": "CW + egress gate · shared",
}
ALL_COLORS = ("#737373", "#D55E00", "#E69F00", "#0072B2",
              "#CC79A7", "#CC79A7", "#009E73", "#009E73", "#6752A3", "#6752A3")
SEEDS = set(range(1, 11))
CHUNK = 4 * 1024 * 1024


def load_cells(path, interval, treatments):
    cells = {(sc, mode): {} for sc in SCENARIOS for mode in treatments}
    with path.open(newline="") as f:
        for row in csv.DictReader(f):
            key = row["scenario"], row["treatment"]
            if int(row.get("chunk_bytes", row.get("chunk"))) != CHUNK or key not in cells:
                continue
            seed = int(row["seed"])
            if seed in cells[key] or row.get("status", "completed") != "completed":
                raise ValueError(f"{path}: duplicate or incomplete case {key}, seed {seed}")
            cells[key][seed] = row
    draws = np.random.default_rng(20261128).integers(0, len(SEEDS), size=(10_000, len(SEEDS)))
    summary, points = [], []
    for (sc, mode), group in cells.items():
        if set(group) != SEEDS:
            raise ValueError(f"{path}: expected seeds 1–10 for {sc}/{mode}, got {sorted(group)}")
        identity = dict(alpha_interval_us=interval, chunk_bytes=CHUNK, scenario=sc, treatment=mode)
        for seed, r in sorted(group.items()):
            points.append(dict(**identity, seed=seed, cct_ns=int(r["cct_ns"]),
                               cct_ms=int(r["cct_ns"])/1e6,
                               receiver_sequence_gap_notifications=int(r["receiver_ooo_notifications"])))
        values = np.array([int(group[s]["cct_ns"]) / 1e6 for s in sorted(SEEDS)])
        low, high = median_bootstrap_interval(values, draws)
        summary.append(dict(**identity, n=len(group), median_cct_ms=np.median(values),
                            ci95_lower_ms=low, ci95_upper_ms=high,
                            runs_with_receiver_gaps=sum(int(r["receiver_ooo_notifications"]) > 0
                                                        for r in group.values())))
    return summary, points


def render(output, records, intervals, y_max, treatments, colors, slide=False):
    expanded = len(treatments) > 5
    if expanded:
        size = (13, 6) if slide else (14, 4.7)
    else:
        size = (12, 5.3) if slide else (11.6, 3.6)
    fonts = ({"font.size": 15, "axes.labelsize": 16, "axes.titlesize": 17,
              "legend.fontsize": 13} if slide else {})
    with plt.rc_context({**STYLE, **fonts}):
        fig, axes = plt.subplots(1, len(intervals), figsize=size, sharey=True, squeeze=False)
        top = .68 if expanded and slide else (.66 if expanded else (.77 if slide else .76))
        fig.subplots_adjust(top=top, bottom=.13 if slide else .16,
                            left=.085, right=.985, wspace=.095)
        x = np.arange(len(SCENARIOS))
        for panel, (ax, interval) in enumerate(zip(axes[0], intervals)):
            for i, (mode, label) in enumerate(treatments.items()):
                values = [next(r for r in records if (r["alpha_interval_us"], r["scenario"], r["treatment"])
                               == (interval, sc, mode)) for sc in SCENARIOS]
                height = np.array([r["median_cct_ms"] for r in values])
                err = (height - [r["ci95_lower_ms"] for r in values],
                       [r["ci95_upper_ms"] for r in values] - height)
                spacing = .82 / len(treatments)
                ax.bar(x+(i-(len(treatments)-1)/2)*spacing, height, width=spacing*.92,
                       color=colors[i], label=label,
                       hatch="///" if mode.endswith("-separated") else None,
                       edgecolor="#252525" if expanded else None, linewidth=.35 if expanded else 0,
                       yerr=err, error_kw=dict(ecolor="#202020", elinewidth=.8,
                                               capsize=2.4, capthick=.8))
            ax.set_xticks(x, list(SCENARIOS.values()))
            ax.set_ylim(0, y_max)
            if not slide:
                ax.set_title(f"({'ab'[panel]}) {interval} µs", pad=7)
        axes[0, 0].set_ylabel("Collective completion time (ms)")
        handles, labels = axes[0, 0].get_legend_handles_labels()
        if expanded:
            fig.suptitle("Collective Completion Time Across Workload Scenarios",
                         fontsize=21 if slide else 15, y=.985)
        fig.legend(handles, labels, loc="upper center",
                   bbox_to_anchor=(.53, .89 if expanded else .985),
                   ncol=(3 if slide else 5), columnspacing=1.2, handlelength=1.1,
                   handletextpad=.45)
        for ext in ("pdf", "png"):
            fig.savefig(output.with_suffix("."+ext), dpi=350)
        plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs-1us", type=Path, default=Path("results/submission/profile-f-1us/runs.csv"))
    parser.add_argument("--runs-55us", type=Path, default=Path("results/final-evaluation/main-evaluation/runs.csv"))
    parser.add_argument("--output", type=Path, default=Path("results/profile-f-overall-4mib"))
    parser.add_argument("--all-treatments", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    if args.all_treatments:
        treatments = {mode: ALL_LABELS[mode] for mode in ALL_ORDER}
        colors = ALL_COLORS
    else:
        treatments, colors = TREATMENTS, COLORS
    a, a_points = load_cells(args.runs_1us, 1, treatments)
    b, b_points = load_cells(args.runs_55us, 55, treatments)
    write_csv(args.output/"plotted-cct.csv", a+b)
    write_csv(args.output/"per-seed-cct.csv", a_points+b_points)
    write_csv(args.output/"presentation-1us-data.csv", a)
    y_max = 25 * np.ceil(max(r["ci95_upper_ms"] for r in a+b)/25)
    render(args.output/"overall-cct-4mib", a+b, (1, 55), y_max, treatments, colors)
    render(args.output/"overall-cct-4mib-presentation", a, (1,), y_max, treatments, colors, slide=True)


if __name__ == "__main__":
    main()
