"""Plot the Figure 4(a) egress-gating ablation from three completed seed-1 runs."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

from analysis.common.profile_f_metrics import write_csv
from analysis.diagnostics.run_figure4_egress import REFERENCE
from analysis.plot_figure4_diagnostics import STYLE, save

TREATMENTS = {
    "off": ("DCQCN", "#343a40", "--"),
    "on": ("Adaptive Symphony", "#a45818", "-"),
    "egress": ("Egress-gated Symphony", "#0072b2", "-"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("egress_run", type=Path, help="run directory containing summary.json")
    parser.add_argument("--reference", type=Path, default=REFERENCE,
                        help="archived seed-1 directory containing off and on")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    directories = {"off": args.reference / "off", "on": args.reference / "on",
                   "egress": args.egress_run}
    runs = {mode: json.loads((folder / "summary.json").read_text())
            for mode, folder in directories.items()}
    if not runs["off"]["routes"] or any(r["routes"] != runs["off"]["routes"] for r in runs.values()):
        parser.error("Plot requires matched ECMP routes across the three summaries.")

    args.output.mkdir(parents=True, exist_ok=True)
    points = []
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(7.1, 3.9), layout="constrained")
        for mode, (label, color, linestyle) in TREATMENTS.items():
            run = runs[mode]
            elapsed, steps = zip(*run["timeline"])
            if (run["mode"] != mode or run["seed"] != 1 or run["rail_layout"] != "dedicated"
                    or elapsed[0] != 0 or elapsed[-1] != run["cct_ns"] or steps[-1] != 0):
                raise ValueError(f"Incomplete or mismatched Figure 4 summary for {mode}")
            time_ms = [t / 1e6 for t in elapsed]
            ax.step(time_ms, steps, where="post", color=color, linestyle=linestyle,
                    label=f"{label} ({run['cct_ns'] / 1e6:,.0f} ms)")
            points.extend(dict(mode=mode, elapsed_ms=t, active_steps=n)
                          for t, n in zip(time_ms, steps))
        ax.set(xlabel="Time from collective start (ms)", ylabel="Active logical steps")
        ax.set_xlim(left=0)
        ax.set_ylim(bottom=0)
        ax.yaxis.set_major_locator(MaxNLocator(integer=True, nbins=6))
        ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(0, 1.01),
                  ncol=2, fontsize=9, borderaxespad=0)
        save(fig, args.output, "figure4a-egress-gating")
    write_csv(args.output / "figure4a-egress-gating.csv", points)
    print(f"Saved PDF, PNG, and CSV to {args.output}")


if __name__ == "__main__":
    main()
