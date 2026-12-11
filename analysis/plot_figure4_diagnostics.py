"""Plot full-run service, step ACK timing, and QP occupancy from Figure 4 logs."""
import argparse
import csv
import gzip
import json
from itertools import groupby
from pathlib import Path

from analysis.plot_final_evaluation_redesign import STYLE
import matplotlib.pyplot as plt
import numpy as np

from analysis.common.profile_f_metrics import write_csv

MODES = {"off": ("DCQCN", "#343a40"), "on": ("Adaptive Symphony", "#a45818"),
         "late": ("Late-start Symphony", "#0072b2")}
BIN_NS = 25_000_000
UPLINK_CAPACITY_GBPS = 160


def step_times(folder):
    steps = [{} for _ in range(62)]
    origin = None
    with gzip.open(folder/"collective.log.gz", "rb") as stream:
        for line in stream:
            if not line.startswith(b"RING_TRANSFER "):
                continue
            f = dict(item.split(b"=", 1) for item in line.split()[1:])
            step = int(f[b"step"]) + (31 if f[b"phase"] == b"all-gather" else 0)
            flow = int(f[b"flow_id"])
            assert flow not in steps[step]
            steps[step][flow] = int(f[b"completion_ns"])
            start = int(f[b"start_ns"])
            origin = start if origin is None else min(start, origin)
    if any(len(step) != 128 for step in steps):
        raise ValueError(f"Missing transfers in {folder}")
    return origin, [(min(s.values())-origin, max(s.values())-origin) for s in steps]


def uplink_bins(folder, origin):
    """Difference cumulative wire counters at the monitoring timestamps."""
    last = None
    with (folder/"uplink.txt").open(newline="") as stream:
        for timestamp, group in groupby(csv.reader(stream), key=lambda row: int(row[0])):
            # The file contains the 16 transmitting ToR-to-spine ports.
            rows = list(group)
            if len(rows) != 16:
                raise ValueError(f"Incomplete uplink monitoring timestamp {timestamp}")
            wire = sum(int(row[3]) for row in rows)
            if last is not None:
                prev, cumulative = last
                assert timestamp > prev and wire >= cumulative
                yield prev-origin, timestamp-origin, wire-cumulative
            last = timestamp, wire


def qp_bins(folder, origin, tail):
    """Integrate sample-and-hold QP counts between 10 µs monitor events."""
    last = None
    with (folder/"conn.txt").open(newline="") as stream:
        for timestamp, group in groupby(csv.reader(stream), key=lambda row: int(row[0])):
            rows = list(group)
            if len(rows) != 32:
                raise ValueError(f"Incomplete connection monitoring timestamp {timestamp}")
            if last is not None:
                prev, outstanding, has_bytes = last
                yield prev-origin, timestamp-origin, outstanding, has_bytes
            last = timestamp, sum(int(r[2]) for r in rows), sum(int(r[3]) for r in rows)
    if last is not None:
        timestamp, outstanding, has_bytes = last
        if timestamp-origin < tail:
            yield timestamp-origin, tail, outstanding, has_bytes


def aggregate(intervals):
    bins = []
    for lo, hi, *values in intervals:
        while lo < hi:
            index = lo // BIN_NS
            end = min(hi, (index+1)*BIN_NS)
            if index == len(bins):
                bins.append([0]*(len(values)+1))
            bin_values = bins[index]
            bin_values[0] += end-lo
            for j,value in enumerate(values,1):
                bin_values[j] += value*(end-lo)
            lo = end
    return bins


def save(fig, out, name):
    for ext in ("pdf", "png"):
        fig.savefig(out/f"{name}.{ext}", dpi=350)
    plt.close(fig)


def plot_uplink(out, uplink, modes):
    fig, ax = plt.subplots(figsize=(7.6, 3.6), layout="constrained")
    for mode in modes:
        label, color = MODES[mode]
        rows = [r for r in uplink if r["mode"] == mode]
        if rows:
            ax.plot([float(r["start_ms"]) for r in rows],
                    [float(r["utilization_pct"]) for r in rows],
                    color=color, label=label, lw=1.25)
    ax.set(xlabel="Time since collective start (ms)", ylabel="ToR uplink utilization (%)",
           ylim=(0, 105), title="ToR Uplink Utilization")
    ax.legend()
    save(fig, out, "uplink-utilization")


def render(out, steps, uplink, qps):
    with plt.rc_context(STYLE):
        plot_uplink(out, uplink, MODES)

        fig, axes = plt.subplots(2,1,figsize=(7.6,5),sharex=True,layout="constrained")
        axes[1].axhline(0,color=".6",lw=.8,ls="--")
        for mode,(label,color) in MODES.items():
            r=[x for x in steps if x["mode"]==mode]
            if not r:
                continue
            axes[0].plot([x["step"] for x in r],[x["last_ack_ms"] for x in r],
                         color=color,label=label,lw=1.45)
            if mode!="off":
                axes[1].plot([x["step"] for x in r],[x["delta_vs_dcqcn_ms"] for x in r],
                             color=color,lw=1.45,label=label)
        axes[0].set(ylabel="Last ACK (ms)",title="Logical Step Completion")
        axes[1].set(xlabel="Logical step (zero-based)",ylabel="Difference vs. DCQCN (ms)")
        axes[0].legend()
        save(fig,out,"step-completion-difference")

        fig, axes = plt.subplots(2,1,figsize=(7.6,5),sharex=True,layout="constrained")
        for mode,(label,color) in MODES.items():
            r=[x for x in qps if x["mode"]==mode]
            u=[x for x in uplink if x["mode"]==mode]
            if not r:
                continue
            x=[z["start_ms"] for z in r]
            axes[0].plot(x,[z["mean_outstanding_qps"] for z in r],color=color,lw=1.2,label=label)
            axes[0].plot(x,[z["mean_qps_with_unsent_bytes"] for z in r],color=color,lw=1.0,ls="--")
            axes[1].plot([z["start_ms"] for z in u],[z["wire_gbps"] for z in u],color=color,lw=1.2)
        axes[0].set(title="Outgoing QPs and Fabric Sending Rate",ylabel="QP count")
        axes[0].legend()
        axes[1].set(xlabel="Time since collective start (ms)",ylabel="ToR uplink wire rate (Gb/s)")
        fig.supxlabel("Solid QP lines: outstanding until ACK · dashed: QPs with bytes left to send",fontsize=9)
        save(fig,out,"active-qps-and-sending-rate")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seed_folder",type=Path,help="run directory, or a CSV with --saved-uplink")
    parser.add_argument("output",type=Path)
    parser.add_argument("--saved-uplink", action="store_true",
                        help="plot the two primary treatments from the saved uplink-service CSV")
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    if args.saved_uplink:
        with args.seed_folder.open(newline="") as stream:
            uplinks = [row for row in csv.DictReader(stream) if row["mode"] in ("off", "on")]
        if {row["mode"] for row in uplinks} != {"off", "on"}:
            parser.error("uplink CSV must contain DCQCN and original Symphony")
        write_csv(args.output/"uplink-service.csv", uplinks)
        with plt.rc_context(STYLE):
            plot_uplink(args.output, uplinks, ("off", "on"))
        return
    steps,uplinks,qps=[],[],[]
    baseline=None
    for mode in MODES:
        folder=args.seed_folder/mode
        state=folder/"summary.json"
        if not state.exists():
            print(f"{mode}: still incomplete, omitted")
            continue
        summary=json.loads(state.read_text())
        end=summary["cct_ns"]
        start, times=step_times(folder)
        assert max(b for a,b in times)==end
        if mode=="off":
            baseline=times
        for i,(a,b) in enumerate(times):
            steps.append(dict(mode=mode,step=i,first_ack_ms=a/1e6,last_ack_ms=b/1e6,
                              finish_span_ms=(b-a)/1e6,delta_vs_dcqcn_ms=(b-baseline[i][1])/1e6))
        wire=aggregate((a,b,w/(b-a)) for a,b,w in uplink_bins(folder,start))
        for i,(span,byte_count) in enumerate(wire):
            rate=byte_count*8/span
            uplinks.append(dict(mode=mode,start_ms=i*25,end_ms=(i*BIN_NS+span)/1e6,
                                wire_bytes=round(byte_count),wire_gbps=rate,
                                utilization_pct=100*rate/UPLINK_CAPACITY_GBPS))
        for i,(span,n,active) in enumerate(aggregate(qp_bins(folder,start,end))):
            qps.append(dict(mode=mode,start_ms=i*25,end_ms=(i*BIN_NS+span)/1e6,
                            mean_outstanding_qps=n/span,mean_qps_with_unsent_bytes=active/span))
    for file,data in (("step-completion",steps),("uplink-service",uplinks),("qp-occupancy",qps)):
        write_csv(args.output/f"{file}.csv",data)
    render(args.output,steps,uplinks,qps)


if __name__=="__main__":
    main()
