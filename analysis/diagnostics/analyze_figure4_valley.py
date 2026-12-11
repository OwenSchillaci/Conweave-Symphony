"""Measure locality, feedback, and pacing in the Figure 4 prefix replay."""
import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
from statistics import median

import matplotlib.pyplot as plt
import numpy as np

from analysis.common.profile_f_metrics import write_csv
from analysis.plot_figure4_diagnostics import STYLE, save

ORIGIN_MS = 10
UPLINKS = {(tor, port) for tor in range(32, 36) for port in range(33, 37)}
PERIODS = {"descent": (1530, 1552), "valley": (1552, 1566),
           "rebound": (1576, 1584), "next_overlap": (1592, 1600)}


def analyze(replay, reference, output):
    output.mkdir(parents=True, exist_ok=True)
    records = defaultdict(list)
    with gzip.open(replay / "window.log.gz", "rt") as stream:
        for line in stream:
            if line.startswith(("SYMPHONY_", "FIGURE4_FLOW_SAMPLE ", "FIGURE4_EGRESS ", "RING_TRANSFER ")):
                kind, *pairs = line.split()
                records[kind].append(dict(pair.split("=", 1) for pair in pairs))
    baseline = json.loads((reference / "summary.json").read_text())
    routes = baseline["routes"]
    transfer_metadata = {}
    transfer_log = reference / "collective.log.gz"
    if not transfer_log.is_file():
        transfer_log = reference / "transfer-events.log.gz"
    with gzip.open(transfer_log, "rt") as stream:
        for line in stream:
            if line.startswith("RING_TRANSFER "):
                f = dict(item.split("=", 1) for item in line.split()[1:])
                transfer_metadata[int(f["flow_id"])] = f
    for f in records["RING_TRANSFER"]:
        assert transfer_metadata[int(f["flow_id"])] == f

    marks = [r for r in records["SYMPHONY_DEQUEUE"] if r["mark"] in {"symphony", "both"}]
    scope = defaultdict(Counter)
    data_marks = defaultdict(list)
    for r in marks:
        t = int(r["time_ns"]) / 1e6 - ORIGIN_MS
        port = int(r["switch"]), int(r["egress"])
        region = "source uplink" if port in UPLINKS else "spine" if port[0] >= 36 else "ToR downlink"
        earlier = int(r["earlier_queued"])
        for group in ("all hops", region):
            scope[group]["decisions"] += 1
            scope[group]["no_earlier"] += earlier == 0
            scope[group]["dual_at_hop"] += r["mark"] == "both"
        data_marks[r["packet_uid"]].append(r)
        r["elapsed_ms"] = t
        r["region"] = region

    feedback = {r["ack_uid"]: r for r in records["SYMPHONY_FEEDBACK"]}
    cnps = defaultdict(list)
    joined_counts = Counter()
    for r in records["SYMPHONY_CNP"]:
        row = feedback.get(r["ack_uid"])
        hops = data_marks.get(row["packet_uid"], []) if row else []
        r["stamp"] = int(r["time_ns"])
        if row:
            assert int(row["time_ns"]) <= r["stamp"]
            assert row["flow_id"] == r["flow_id"]
            assert all(int(h["time_ns"]) <= int(row["time_ns"]) for h in hops)
        r["packet"] = row["packet_uid"] if row else ""
        r["traced_symphony"] = bool(hops)
        r["all_no_earlier"] = bool(hops) and all(int(h["earlier_queued"]) == 0 for h in hops)
        r["traced_dual"] = any(h["mark"] == "both" for h in hops)
        joined_counts["feedback_uid_matched"] += bool(row)
        joined_counts["traced_symphony"] += bool(hops)
        joined_counts["all_no_earlier"] += r["all_no_earlier"]
        joined_counts["traced_dual"] += r["traced_dual"]
        if r["finished"] == "0":
            cnps[r["flow_id"]].append(r)
    for sequence in cnps.values():
        sequence.sort(key=lambda r: r["stamp"])
    arrival_times = {flow: [r["stamp"] for r in seq] for flow, seq in cnps.items()}
    cuts = []
    for r in records["SYMPHONY_RATE"]:
        stamp = int(r["time_ns"])
        if stamp - 4001 < (1530 + ORIGIN_MS) * 1_000_000 or r["finished"] == "1":
            continue
        flow = r["flow_id"]
        times = arrival_times[flow]
        # Consider the 4 us decrease-check interval and the 1 ns first-check offset.
        candidates = cnps[flow][bisect_left(times, stamp - 4001):bisect_left(times, stamp + 1)]
        if not candidates:
            continue
        cuts.append(dict(elapsed_ms=stamp/1e6 - ORIGIN_MS, flow_id=int(flow),
                         step=int(flow) % 62, before_gbps=int(r["before_bps"])/1e9,
                         after_gbps=int(r["after_bps"])/1e9, cnps=len(candidates),
                         cnp_uids=" ".join(c["ack_uid"] for c in candidates),
                         data_uids=" ".join(c["packet"] or "?" for c in candidates),
                         traced_symphony=sum(c["traced_symphony"] for c in candidates),
                         all_no_earlier=sum(c["all_no_earlier"] for c in candidates),
                         traced_dual=sum(c["traced_dual"] for c in candidates)))

    rates = []
    for r in records["FIGURE4_FLOW_SAMPLE"]:
        ident = int(r["flow_id"])
        f = transfer_metadata[ident]
        tor = 32 + int(f["src"]) // 8
        source_port = int(routes[str(ident)][str(tor)])
        rates.append(dict(elapsed_ms=int(r["bin_ms"])-ORIGIN_MS, flow_id=ident,
                          step=ident % 62, tor=tor, uplink=source_port, packets=int(r["packets"]),
                          configured_rate_gbps=int(r["rate_sum"])/int(r["packets"])/1e9,
                          payload_gbps=int(r["packets"])*1000*8/1e6,
                          min_rate_gbps=int(r["min_rate"])/1e9, max_rate_gbps=int(r["max_rate"])/1e9))

    periods = []
    for name, (start, end) in PERIODS.items():
        for step in ("all", 18, 19, 20):
            rr = [r for r in rates if start <= r["elapsed_ms"] < end
                  and (step == "all" or step == r["step"])]
            mm = [r for r in marks if start <= r["elapsed_ms"] < end
                  and (step == "all" or step == int(r["step"]))]
            c = [r for r in cuts if start <= r["elapsed_ms"] < end
                 and (step == "all" or step == r["step"])]
            periods.append(dict(period=name, start_ms=start, end_ms=end, step=step,
                                sending_qp_bins=len(rr), payload_gbps=sum(r["payload_gbps"] for r in rr)/(end-start),
                                qp_bin_lt1=sum(r["configured_rate_gbps"] < 1 for r in rr),
                                qp_bin_lt2_5=sum(r["configured_rate_gbps"] < 2.5 for r in rr),
                                qp_bin_lt5=sum(r["configured_rate_gbps"] < 5 for r in rr),
                                marks=len(mm), marks_no_earlier=sum(int(r["earlier_queued"]) == 0 for r in mm),
                                cuts=len(c), cuts_with_traced_symphony=sum(r["traced_symphony"] > 0 for r in c),
                                cuts_all_traced_no_earlier=sum(r["all_no_earlier"] == r["cnps"] for r in c)))
    utilization = defaultdict(int)
    with (replay / "uplink-window.txt").open() as stream:
        for line in stream:
            time, _, _, count = map(int, line.split(","))
            if time % 1_000_000 == 0:
                utilization[time // 1_000_000 - ORIGIN_MS] += count
    completed_step_18 = max(int(f["completion_ns"]) for f in transfer_metadata.values()
                            if int(f["flow_id"]) % 62 == 18) / 1e6 - ORIGIN_MS
    plot_window(output, rates, marks, utilization, completed_step_18)
    write_csv(output / "phase-summary.csv", periods)
    write_csv(output / "qp-samples.csv", rates)
    write_csv(output / "rate-cuts.csv", cuts)
    (output / "trace-summary.json").write_text(json.dumps({
        "record_counts": {k: len(v) for k, v in records.items()},
        "mark_scope": scope, "unique_symphony_marked_packets": len(data_marks),
        "cnp_joins": joined_counts, "cuts_with_candidate_feedback": len(cuts),
        "cuts_with_traced_symphony": sum(r["traced_symphony"] > 0 for r in cuts),
        "cuts_all_traced_no_earlier": sum(r["all_no_earlier"] == r["cnps"] for r in cuts),
    }, indent=2)+"\n")


def plot_window(output, rates, marks, uplink, step_end):
    # The 1600 ms uplink boundary is outside the retained trace.
    times = list(range(1530, 1599))
    assert all(t in uplink and t + 1 in uplink for t in times)
    # 160 Gb/s over 1 ms is 160 million bits; report the percentage.
    use = [(uplink[t+1]-uplink[t])*8/1.6e6 for t in times]
    per_step = defaultdict(list)
    for r in rates:
        per_step[r["step"], r["elapsed_ms"]].append(r)
    payload = [[sum(r["payload_gbps"] for r in per_step[step, t]) for t in times]
               for step in (18, 19, 20)]
    count = Counter((int(m["elapsed_ms"]), int(m["earlier_queued"]) > 0) for m in marks)
    paced = [[median(r["configured_rate_gbps"] for r in per_step[step, t])
              if per_step[step, t] else np.nan for t in times] for step in (18, 19)]

    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(3, 1, figsize=(7.25, 5.7), sharex=True, layout="constrained")
        x = np.array(times)+.5
        axes[0].stackplot(x, *payload, labels=("Step 18", "Step 19", "Step 20"),
                          colors=("#98bbc4", "#e0ae8d", "#d8d2b0"), alpha=.85, step="mid")
        axes[0].set_ylabel("Sender payload (Gb/s)")
        ax = axes[0].twinx()
        ax.plot(x, use, color="#343a40", label="Uplink utilization")
        ax.set_ylim(0, 110)
        ax.set_ylabel("Uplink utilization (%)")
        ax.spines["right"].set_visible(True)
        handles, labels = axes[0].get_legend_handles_labels()
        h2, l2 = ax.get_legend_handles_labels()
        axes[0].legend(handles+h2, labels+l2, loc="upper left", ncol=2, frameon=False, fontsize=8)
        for step, values, color in zip((18, 19), paced, ("#276878", "#a45818")):
            axes[1].plot(x, values, color=color, label=f"Step {step}")
        axes[1].set_ylabel("Median pacing (Gb/s)")
        axes[1].legend(frameon=False, ncol=2, fontsize=8)
        no_earlier = np.array([count[t, False] for t in times])
        axes[2].bar(x, no_earlier, color="#5c6c7c", width=1, label="No earlier step queued")
        axes[2].bar(x, [count[t, True] for t in times], bottom=no_earlier, width=1,
                    color="#579078", label="Earlier step queued")
        axes[2].set(ylabel="Symphony marks / ms", xlabel="Elapsed collective time (ms)")
        axes[2].set_ylim(0, 3150)
        axes[2].legend(frameon=False, ncol=2, fontsize=8)
        for axis in axes:
            axis.axvline(step_end, color=".3", linestyle=":", linewidth=.9)
        save(fig, output, "valley-replay")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("replay", "reference", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    analyze(args.replay, args.reference, args.output)
