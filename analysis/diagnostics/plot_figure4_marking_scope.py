"""Plot marking locality in the instrumented Figure 4 valley replay."""
import argparse
import json
from pathlib import Path

from analysis.common.profile_f_metrics import write_csv
from analysis.plot_profile_f_marking_scope import render_marking_scope

LABELS = {
    "all hops": "All egresses",
    "source uplink": "ToR uplink",
    "spine": "Spine egress",
    "ToR downlink": "ToR downlink",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace_summary", type=Path, help="valley-replay/trace-summary.json")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    scope = json.loads(args.trace_summary.read_text())["mark_scope"]
    rows = []
    for egress, label in LABELS.items():
        total = scope[egress]["decisions"]
        absent = scope[egress]["no_earlier"]
        rows.append(dict(egress=egress, label=label, seed=1, chunk_bytes=8_000_000,
                         treatment="Adaptive Symphony", alpha_interval_us=1,
                         start_elapsed_ms=1530, end_elapsed_ms=1600,
                         total_marks=total, earlier_queued=total-absent,
                         no_earlier_queued=absent, earlier_queued_pct=100*(total-absent)/total,
                         no_earlier_queued_pct=100*absent/total))
    for key in ("total_marks", "earlier_queued", "no_earlier_queued"):
        assert rows[0][key] == sum(r[key] for r in rows[1:])
    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(args.output / "plotted-marking-scope.csv", rows)
    render_marking_scope(rows, args.output)


if __name__ == "__main__":
    main()
