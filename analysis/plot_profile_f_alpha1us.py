"""Regenerate the Profile F main-matrix figure set for a complete 1 µs sweep."""
import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from multiprocessing import get_context
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from analysis import plot_final_evaluation as original
from analysis import plot_final_evaluation_redesign as plots
from analysis.common.paired_metrics import cct_improvement
from analysis.common.profile_f_metrics import write_csv
from analysis.plot_profile_f_matrix import CHUNKS, SEEDS, SCENARIOS, collect, csv_rows, paired
from analysis.run_profile_f import TREATMENTS


def load_jobs(sweep):
    jobs = []
    combinations = {(scenario, mode) for scenario in SCENARIOS for mode in TREATMENTS}
    for chunk in CHUNKS:
        for seed in SEEDS:
            batch = sweep / f"bytes-{chunk}" / f"seed-{seed}"
            summaries = csv_rows(batch / "summary.csv")
            statuses = csv_rows(batch / "run-status.csv")
            for rows in (summaries, statuses):
                if (len(rows) != len(combinations)
                    or {(r["scenario"], r["treatment"]) for r in rows} != combinations
                    or any((int(r["chunk"]), int(r["seed"])) != (chunk, seed) for r in rows)):
                    raise ValueError(f"incomplete matrix in {batch}")
            status = {(r["scenario"],r["treatment"]):r for r in statuses}
            for r in summaries:
                key = r["scenario"], r["treatment"]
                folder = batch.joinpath(*key)
                if status[key]["status"] != "completed":
                    raise ValueError(f"run did not complete in {folder}")
                config = (folder/"scenario.txt").read_text().splitlines()
                if [line.split()[1] for line in config if line.startswith("ALPHA_RESUME_INTERVAL ")] != ["1"]:
                    raise ValueError(f"expected explicit 1 µs interval in {folder}")
                jobs.append((folder, r, status[key]))
    return jobs


def write_metrics(output, jobs, workers):
    with ProcessPoolExecutor(max_workers=workers, mp_context=get_context("spawn")) as pool:
        tasks = [pool.submit(collect, *job) for job in jobs]
        data = [task.result() for task in tasks]
    return save_metrics(output, data)


def save_metrics(output, data):
    keys = ("chunk", "scenario", "seed", "treatment")
    cct = {(int(r["chunk"]), r["scenario"], int(r["seed"]), r["treatment"]):
           float(r["cct_ms"]) for r in data}
    expected = {(c, sc, s, m) for c in CHUNKS for sc in SCENARIOS for s in SEEDS
                for m in TREATMENTS}
    if len(data) != len(expected) or cct.keys() != expected:
        raise ValueError(f"Incomplete or duplicate Profile F matrix keyed by {keys}")
    metrics = output/"main-evaluation"
    metrics.mkdir(parents=True, exist_ok=True)
    write_csv(metrics/"mechanism-metrics.csv", data)
    medians = []
    for c in CHUNKS:
        for scenario in SCENARIOS:
            for mode in TREATMENTS:
                rates = [cct[c,scenario,s,mode] for s in SEEDS]
                q1, middle, q3 = np.quantile(rates,[.25,.5,.75])
                medians.append(dict(chunk_bytes=c,scenario=scenario,treatment=mode,
                                    n=len(rates),median_cct_ms=middle,q1_cct_ms=q1,q3_cct_ms=q3))
    write_csv(metrics/"median-cct.csv",medians)
    return cct


def render(output,cct):
    draws=np.random.default_rng(20261128).integers(0,len(SEEDS),size=(10000,len(SEEDS)))
    def gain(c,sc,v,b):
        return [cct_improvement(cct[c,sc,s,v],cct[c,sc,s,b]) for s in SEEDS]
    figures = {
        "main/02a-feedback-cct":partial(plots.feedback_cct,gain,draws),
        "main/04-conweave-ablation-4MiB":partial(plots.ablation,cct,4194304),
        "main/05a-mechanisms-marking-and-service":partial(plots.mechanisms,output,tuple(original.MECHANISMS[i] for i in (0,2,4,5))),
        "main/05b-mechanisms-overlap-and-rate-cuts":partial(plots.mechanisms,output,tuple(original.MECHANISMS[i] for i in (1,3))),
        "main/06a-final-cct-scaling":partial(plots.scaling,cct),
        "main/06b-final-paired-cct":partial(plots.final_gains,gain,draws),
        "main/07-modified-symphony-ecmp":partial(plots.scaling,cct,ecmp=True),
        "appendix/A1-overall-cct":partial(plots.overview,output),
        "support/ablation-paired-shared":partial(plots.paired_ablation,gain,draws,""),
        "support/ablation-paired-separated":partial(plots.paired_ablation,gain,draws,"-separated"),
        "support/ecmp-paired-cct":partial(plots.final_gains,gain,draws,ecmp=True),
        "support/paired-mechanism-deltas":partial(plots.reused,original.mechanism,
                      "Local minus switch-wide adaptation · 2 MiB · paired 95% intervals",output,draws),
    }
    for c in CHUNKS[:-1]:
        figures[f"support/ablation-absolute-{c}B"]=partial(plots.ablation,cct,c)
    metrics=original.MECHANISMS + (("median_last_cnp_to_ack_ms","Last CNP to ACK (ms)"),
                                  ("queue_marks","Queue ECN marks"),
                                  ("forwarded_reroutes","Forwarded reroutes"))
    for k,label in metrics:
        figures[f"appendix/A3-{k}"]=partial(plots.scaling_metric,output,k,label)
    with plt.rc_context(plots.STYLE):
        for name, make in figures.items():
            dest=output/name
            dest.parent.mkdir(parents=True,exist_ok=True)
            fig=make()
            fig.text(.995,.992,"DCQCN alpha period: 1 µs",ha="right",va="top",fontsize=7)
            for ext in ("pdf","png"):
                fig.savefig(dest.with_suffix("."+ext),dpi=240)
            plt.close(fig)


def render_report(output, cct):
    draws = np.random.default_rng(20261128).integers(0, len(SEEDS), size=(10000, len(SEEDS)))

    def gain(chunk, scenario, treatment, baseline):
        return [cct_improvement(cct[chunk, scenario, seed, treatment],
                                cct[chunk, scenario, seed, baseline]) for seed in SEEDS]

    data = {key: dict(seed=key[2], cct_ms=value) for key, value in cct.items()}
    original_mode, gated, local = original.ORIGINAL, original.EGRESS, original.FINAL[1]
    feedback = [(mode + "-separated", mode) for mode in (original_mode, local)]
    local_alpha = [(local + policy, baseline + (policy if baseline == gated else ""))
                   for baseline in (gated, original.FINAL[0]) for policy in original.POLICIES]
    def save_pairs(name, contrasts):
        samples, stats = paired(data, contrasts)
        write_csv(output / f"{name}-paired-cct.csv", samples)
        write_csv(output / f"{name}-paired-summary.csv", stats)
        return samples

    save_pairs("feedback", feedback)
    by_size = defaultdict(list)
    for row in save_pairs("local-alpha", local_alpha):
        if row["chunk"] in CHUNKS[-2:]:
            by_size[row["chunk"], row["treatment"], row["baseline"]].append(row["improvement_pct"])
    pooled = [dict(chunk=chunk, treatment=treatment, baseline=baseline, n=len(values),
                   wins=sum(value > 0 for value in values), median_pct=float(np.median(values)))
              for (chunk, treatment, baseline), values in by_size.items()]
    write_csv(output / "local-alpha-by-size.csv", pooled)

    with plt.rc_context(plots.STYLE):
        for name, fig in (
            ("feedback-separation", plots.feedback_cct(gain, draws)),
            ("overall-cct", plots.overview(output)),
            ("conweave-ablation-4MiB", plots.ablation(cct, CHUNKS[-1])),
            ("local-alpha-comparisons", local_alpha_figure(pooled)),
        ):
            fig.text(.995, .992, "DCQCN alpha period: 1 µs", ha="right", va="top", fontsize=7)
            for ext in ("pdf", "png"):
                fig.savefig(output / f"{name}.{ext}", dpi=240)
            plt.close(fig)


def local_alpha_figure(rows):
    fig, axes = plots.canvas(1, 2, (8, 3.5), "Local alpha", sharey=True)
    labels = ("Switch-wide alpha", "Standalone ConWeave")
    for ax, title, baseline in zip(axes.flat, labels, (original.EGRESS, original.FINAL[0])):
        plots.rule(ax)
        for i, suffix in enumerate(original.POLICIES):
            variant = original.FINAL[1] + suffix
            points = [r for r in rows if r["treatment"] == variant and
                      r["baseline"] == baseline + (suffix if baseline == original.EGRESS else "")]
            for j, row in enumerate(points):
                x = j + (i - .5) * .3
                y = row["median_pct"]
                ax.bar(x, y, width=.27, color=(plots.GATED, plots.LOCAL)[i],
                       label=("Shared CE", "Separated CE")[i] if j == 0 else None)
                ax.annotate(f'{row["wins"]}/{row["n"]}', (x, y), ha="center",
                            va="bottom" if y >= 0 else "top", fontsize=9)
        ax.set(title=title, xticks=(0, 1), xticklabels=("2 MiB", "4 MiB"))
        ax.margins(y=.22)
    axes[0, 0].set_ylabel("Median paired CCT gain (%)")
    axes[0, 0].legend(loc="upper left")
    plots.caption(fig, "Four scenarios × ten seeds per bar · labels show paired wins")
    return fig


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sweep",type=Path,help="raw sweep directory, or mechanism CSV with --saved")
    parser.add_argument("output",type=Path)
    parser.add_argument("--workers",type=int,default=4)
    parser.add_argument("--saved", action="store_true",
                        help="render from saved 1 µs mechanism metrics without raw logs")
    parser.add_argument("--report-only", action="store_true",
                        help="render the four combined-system report figures and tables")
    args=parser.parse_args()
    if args.saved:
        cct=save_metrics(args.output,csv_rows(args.sweep))
    else:
        cct=write_metrics(args.output,load_jobs(args.sweep),args.workers)
    (render_report if args.report_only else render)(args.output, cct)


if __name__=="__main__":
    main()
