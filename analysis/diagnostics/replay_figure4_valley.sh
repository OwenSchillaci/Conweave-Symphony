#!/usr/bin/env bash
# Replay the seed-1 Adaptive Symphony prefix and retain the 1530–1600 ms window.
set -euo pipefail
cd "$(dirname "$0")/../.."

build=$(realpath "${1:-build}")
archive=$(realpath "${2:-results/submission/figure4-1us/dedicated-rails/bytes-8000000/seed-1/on}")
bin="$build/scratch/network-load-balance"
[[ -x "$bin" && -f "$archive/scenario.txt" ]] || {
    echo "Expected an executable at $bin and a scenario at $archive/scenario.txt" >&2
    exit 1
}

mkdir -p mix/output
if [[ -n ${3:-} ]]; then
    out=$(realpath -m "$3")
    mkdir -p "$(dirname "$out")"
    mkdir "$out"
else
    out=$(mktemp -d "$PWD/mix/output/figure4-valley.XXXXXX")
fi
echo "Replay output $out"
sha256sum "$bin" > "$out/build.sha256"

python3 - "$archive" "$out" <<'PY'
from pathlib import Path
import shutil
import sys

from analysis.common.study_common import OUTPUT_KEYS

archive, out = map(Path, sys.argv[1:])
lines = (archive / "scenario.txt").read_text().splitlines()
expected = {
    "RING_DEDICATED_RAILS": "1", "RING_CHUNK_BYTES": "8000000",
    "FLOWGEN_START_TIME": "0.01", "ALPHA_RESUME_INTERVAL": "1",
    "RING_FIGURE4": "2", "RING_FIGURE4_LATE": "0", "SYMPHONY_MODE": "2",
    "SYMPHONY_ADAPTIVE_ALPHA": "1", "RANDOM_SEED": "1",
}
options = dict(line.split(maxsplit=1) for line in lines if line.strip())
for key, value in expected.items():
    if options.get(key) != value:
        sys.exit(f"Unexpected archived setting for {key}: {options.get(key)}")
# One extra millisecond after the observation window lets periodic monitors flush.
changes = {"FLOWGEN_STOP_TIME": "1.611", "SYMPHONY_SCOPE_TRACE": "1",
           "RING_FIGURE4_WORKLOAD_TELEMETRY": "1"}
shutil.copyfile(archive / Path(options["FLOW_INPUT_FILE"]).name, out / "flow.txt")
config = []
for line in lines:
    key = line.split(maxsplit=1)[0] if line.strip() else ""
    if key in changes:
        continue
    if key in OUTPUT_KEYS:
        line = f"{key} {out / Path(options[key]).name}"
    config.append(line)
config.extend(f"{key} {value}" for key, value in changes.items())
(out / "scenario.txt").write_text("\n".join(config) + "\n")
PY

# The archived clock starts at 10 ms. Filter the detailed log before writing it.
lo=1540000000
hi=1610000000
set +e
LD_LIBRARY_PATH="$build${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" "$bin" "$out/scenario.txt" 2>&1 |
    awk -v lo="$lo" -v hi="$hi" '
        /^FIGURE4_FLOW_SAMPLE / {
            if (match($0, / bin_ms=[0-9]+/) &&
                (t=1000000*substr($0,RSTART+8,RLENGTH-8))>=lo && t<hi) print
            next
        }
        /^FIGURE4_EGRESS / {
            if (match($0, / bin=[0-9]+/) &&
                (t=100000*substr($0,RSTART+5,RLENGTH-5))>=lo && t<hi) print
            next
        }
        /^(SYMPHONY_DEQUEUE|SYMPHONY_FEEDBACK|SYMPHONY_CNP|SYMPHONY_RATE|SYMPHONY_RECOVERY) / {
            if (match($0, / time_ns=[0-9]+/) &&
                (t=substr($0,RSTART+9,RLENGTH-9)+0)>=lo && t<hi) print
            next
        }
        {print}
    ' | gzip > "$out/window.log.gz"
status=("${PIPESTATUS[@]}")
set -e

# ns-3 reports an incomplete collective because the replay stops at 1611 ms.
if [[ "${status[*]}" != "1 0 0" ]] ||
    ! zgrep -q '^Ring timed out after ' "$out/window.log.gz"; then
    echo "Unexpected replay exit (${status[*]}). See $out/window.log.gz" >&2
    exit 1
fi
for event in SYMPHONY_DEQUEUE SYMPHONY_RATE FIGURE4_FLOW_SAMPLE; do
    if ! zgrep -q "^$event " "$out/window.log.gz"; then
        echo "Missing $event in the replay window. Check the simulator build." >&2
        exit 1
    fi
done
for trace in uplink conn cnp; do
    sep=,
    [[ "$trace" != cnp ]] || sep=' '
    awk -F "$sep" -v lo="$lo" -v hi="$hi" '$1 >= lo && $1 < hi' \
        "$out/$trace.txt" > "$out/$trace-window.txt"
    if [[ -f "$archive/$trace.txt" ]]; then
        awk -F "$sep" -v lo="$lo" -v hi="$hi" '$1 >= lo && $1 < hi; $1 >= hi {exit}' \
            "$archive/$trace.txt" | diff -q - "$out/$trace-window.txt"
    fi
done
if [[ ! -f "$archive/uplink.txt" || ! -f "$archive/conn.txt" || ! -f "$archive/cnp.txt" ]]; then
    (cd "$out" && sha256sum --check --quiet "$archive/window-monitors.sha256")
fi
echo "Archived uplink, connection, and CNP counters matched throughout the window."
echo "Partial replay complete. See $out/window.log.gz"
