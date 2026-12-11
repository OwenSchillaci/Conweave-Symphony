"""Summarize NOTIFY causes and observed forwarding in the seed-1 provenance replays."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from analysis.common.profile_f_metrics import read_csv, records, write_csv
from analysis.historical.profile_f.analyze_profile_f_pilot import CAUSES, exclusion_cases
from analysis.plot_final_evaluation_redesign import (
    ECMP, LOCAL, ORIGINAL, STYLE, SYMPHONY, canvas, caption,
)
from analysis.run_profile_f import SCENARIOS

MODES = (ORIGINAL, ORIGINAL + "-separated")
PREFIXES = {"CW_PROV_RX", "CW_PROV_NOTIFY", "CW_PROV_EXCLUDE", "CW_PROV_CANDIDATES",
            "CW_PROV_PATH", "CW_PROV_TX", "ECN_PROV_MARK"}
TITLES = ("Clean", "Hotspot", "Rank skew", "Both")


def analyze_case(folder, scenario, mode):
    config = dict(line.split(maxsplit=1) for line in
                  (folder / "scenario.txt").read_text().splitlines() if line.strip())
    expected = {"ALPHA_RESUME_INTERVAL": "1", "RANDOM_SEED": "1", "RING_CHUNK_BYTES": "524288",
                "PROFILE_F_MARK_PROVENANCE": "1", "LB_MODE": "9", "SYMPHONY_MODE": "2"}
    if any(config.get(key) != value for key, value in expected.items()) or (
        (config.get("PROFILE_F_QUEUE_ONLY_NOTIFY") == "1") != mode.endswith("-separated")
    ):
        raise ValueError(f"Unexpected provenance replay settings in {folder}")
    summary = json.loads((folder / "summary.json").read_text())
    if (summary["scenario"], summary["treatment"]) != (scenario, mode):
        raise ValueError(f"Scenario or treatment mismatch in {folder}")
    trace = folder / "provenance.log.gz"
    if not trace.is_file():
        trace = folder / "collective.log"

    events = defaultdict(list)
    for name, row in records(trace, PREFIXES):
        if name != "CW_PROV_RX" or row["ecn"] == 3:
            events[name].append(row)
    sent = {r["notify_uid"]: r for r in events["CW_PROV_NOTIFY"]}
    excluded = Counter(sent[r["notify_uid"]]["causes"] for r in events["CW_PROV_EXCLUDE"])
    if len(sent) != summary["notify"] or sum(excluded.values()) != summary["exclusions"]:
        raise ValueError(f"Incomplete NOTIFY or exclusion trace in {folder}")

    observed = Counter((r["switch"], r["causes"]) for r in events["CW_PROV_RX"]
                       if not r["old_epoch"])
    notified = Counter((r["switch"], r["causes"]) for r in sent.values())
    labels = dict(scenario=scenario, treatment=mode, seed=1, chunk_bytes=524288,
                  dcqcn_alpha_interval_us=1)
    counts = [dict(labels, tor=tor, cause=label,
                   ce_arrivals=observed[tor, value], notifications=notified[tor, value])
              for tor in (12, 13) for value, label in CAUSES.items()]

    choices = exclusion_cases(events, read_csv(folder / "ports.csv"))
    outcomes = Counter(row["outcome"] for row in choices)
    forward = dict(labels, total_forwarded_reroutes=summary["forwarded_reroutes"],
                   **{f"exclusions_{label}": excluded[value] for value, label in CAUSES.items()},
                   symphony_only_first_candidate=len(choices),
                   **{f"symphony_only_{outcome}": outcomes[outcome] for outcome in
                      ("reroute_forwarded", "initial_forwarded", "no_usable_sample",
                       "same_path", "unconfirmed_tx")})
    return counts, forward, [dict(labels, **row) for row in choices]


def plot(counts, forwarding, output):
    with plt.rc_context(STYLE):
        fig, axes = canvas(1, 2, (8.2, 3.6), "NOTIFY provenance and forwarding")
        left, right = axes[0]
        x = np.arange(len(SCENARIOS))
        bottom = np.zeros(len(x))
        for cause, label, color in zip(CAUSES.values(), ("Queue only", "Symphony only", "Both"),
                                       (ECMP, SYMPHONY, LOCAL)):
            values = [sum(r["notifications"] for r in counts if r["scenario"] == scenario
                          and r["treatment"] == ORIGINAL and r["cause"] == cause)
                      for scenario in SCENARIOS]
            left.bar(x, values, bottom=bottom, color=color, label=label)
            bottom += values
        left.set(ylabel="NOTIFYs", title="Shared CE · both ToRs")
        left.legend()

        rows = [row for row in forwarding if row["treatment"] == ORIGINAL]
        assert [row["scenario"] for row in rows] == list(SCENARIOS)
        values = [r["symphony_only_reroute_forwarded"] for r in rows]
        bars = right.bar(x, values, color=SYMPHONY)
        percentages = [f'{100 * n / r["total_forwarded_reroutes"]:.1f}%'
                       if r["total_forwarded_reroutes"] else "—" for r, n in zip(rows, values)]
        right.bar_label(bars, labels=percentages, padding=3, fontsize=9)
        right.set(ylabel="Forwarded reroutes", title="Symphony-only exclusion of first candidate",
                  ylim=(0, max(1, max(values)) * 1.25))
        right.title.set_fontsize(10)
        for ax in axes.flat:
            ax.set_xticks(x, TITLES)
        caption(fig, "Original Symphony with shared CE · 512 KiB · seed 1 · DCQCN alpha period 1 µs")
        for ext in ("pdf", "png"):
            fig.savefig(output / f"feedback-provenance.{ext}", dpi=300)
        plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("replays", type=Path, help="raw or compact replay directory")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    counts, forwarding, decisions = [], [], []
    for scenario in SCENARIOS:
        for mode in MODES:
            observed, paths, choices = analyze_case(args.replays / scenario / mode, scenario, mode)
            counts.extend(observed)
            forwarding.append(paths)
            decisions.extend(choices)
    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(args.output / "notify-by-cause.csv", counts)
    write_csv(args.output / "notify-both-tor13.csv",
              [r for r in counts if r["scenario"] == "both" and r["tor"] == 13])
    write_csv(args.output / "forwarding-summary.csv", forwarding)
    write_csv(args.output / "symphony-exclusion-decisions.csv", decisions)
    plot(counts, forwarding, args.output)


if __name__ == "__main__":
    main()
