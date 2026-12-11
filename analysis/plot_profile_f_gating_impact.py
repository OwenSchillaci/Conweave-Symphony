"""Plot the matched 4 MiB egress-gating contrast at 1 µs."""

import argparse
import csv
from pathlib import Path

from analysis.plot_final_evaluation_redesign import STYLE
import matplotlib.pyplot as plt
import numpy as np

from analysis.common.paired_metrics import cct_improvement, median_bootstrap_interval
from analysis.common.profile_f_metrics import write_csv
from analysis.plot_profile_f_marking_scope import SCENARIOS

BASELINE = "conweave-symphony"
VARIANT = "conweave-symphony-egress"
POLICIES = {"Shared CE": "", "Separated": "-separated"}
SEEDS = tuple(range(1, 11))
CHUNK_BYTES = 4 * 1024 * 1024


def load_cct(path):
    cct = {}
    required = {t + suffix for t in (BASELINE, VARIANT) for suffix in POLICIES.values()}
    with path.open(newline="") as f:
        for r in csv.DictReader(f):
            if int(r["chunk"]) != CHUNK_BYTES or r["treatment"] not in required:
                continue
            k = r["scenario"], r["treatment"], int(r["seed"])
            if k in cct:
                raise ValueError(f"Duplicate case: {k}")
            cct[k] = int(r["cct_ns"])
    expected = {(s, t, seed) for s in SCENARIOS for t in required for seed in SEEDS}
    if cct.keys() != expected:
        raise ValueError(f"Unmatched cases: {cct.keys() ^ expected}")
    return cct


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=Path(
        "results/submission/profile-f-1us/runs.csv"))
    parser.add_argument("--output", type=Path, default=Path("results/profile-f-marking-scope-4mib"))
    args = parser.parse_args()
    cct = load_cct(args.runs)
    draws = np.random.default_rng(20261128).integers(0, len(SEEDS), (10_000, len(SEEDS)))
    plotted, by_seed = [], []
    args.output.mkdir(parents=True, exist_ok=True)

    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(6.6, 3.45))
        fig.subplots_adjust(left=.17, right=.97, bottom=.19, top=.79)
        ax.axvline(0, color=".56", linewidth=.8, linestyle="--", zorder=0)
        for i, (policy, suffix) in enumerate(POLICIES.items()):
            color, marker = (("#00796b", "o"), ("#64748b", "s"))[i]
            for y, (scenario, label) in enumerate(SCENARIOS.items()):
                ref = np.array([cct[scenario, BASELINE+suffix, s] for s in SEEDS])
                gated = np.array([cct[scenario, VARIANT+suffix, s] for s in SEEDS])
                gains = cct_improvement(gated, ref)
                middle = float(np.median(gains))
                low, high = median_bootstrap_interval(gains, draws)
                key = dict(scenario=scenario, label=label, feedback_policy=policy,
                           alpha_interval_us=1, chunk_bytes=CHUNK_BYTES,
                           baseline=BASELINE+suffix, variant=VARIANT+suffix)
                plotted.append(dict(**key, n=len(gains), median_paired_gain_pct=middle,
                                    ci95_lower_pct=low, ci95_upper_pct=high))
                by_seed.extend(dict(**key, seed=s, original_cct_ns=a, gated_cct_ns=b,
                                    paired_gain_pct=g) for s, a, b, g in zip(SEEDS, ref, gated, gains))
                pos = y + (i-.5)*.28
                ax.hlines(pos,low,high,color=color,linewidth=1.4)
                label = "Separated CE" if policy == "Separated" else policy
                ax.plot(middle,pos,marker,color=color,markersize=5,label=label if y==0 else None)
        ax.set(yticks=range(len(SCENARIOS)), yticklabels=list(SCENARIOS.values()),
               xlabel="CCT improvement (%)",
               ylim=(len(SCENARIOS)-.5, -.5))
        min_ci=min(r["ci95_lower_pct"] for r in plotted)
        max_ci=max(r["ci95_upper_pct"] for r in plotted)
        ax.set_xlim(min(0,min_ci)-.6,max_ci+.7)
        fig.suptitle("Effect of Egress Gating on CCT", fontsize=13, y=.97)
        ax.legend(loc="lower center", bbox_to_anchor=(.5, 1.015), ncol=2,
                  columnspacing=1.25, borderaxespad=0, frameon=False)
        for ext in ("pdf", "png"):
            fig.savefig(args.output/f"gating-performance.{ext}",dpi=350)
        plt.close(fig)
    write_csv(args.output/"gating-performance-plotted.csv", plotted)
    write_csv(args.output/"gating-performance-per-seed.csv", by_seed)


if __name__ == "__main__":
    main()
