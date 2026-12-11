#!/usr/bin/env bash
source "$(dirname -- "${BASH_SOURCE[0]}")/common.sh"
usage="Usage: $0 [output-directory]"
if [[ ${1:-} == --help || ${1:-} == -h ]]; then printf '%s\n' "$usage"; exit; fi
[[ $# -le 1 ]] || fail "$usage"

out=${1:-mix/output/smoke-test}
require_simulator
prepare_output "$out"

python3 -m analysis.run_profile_f --build "$build" --output "$out" \
    --chunk 16384 --seed 1 --dcqcn-alpha-interval-us 1 --scenarios clean \
    --treatments dcqcn symphony conweave conweave-symphony conweave-symphony-separated \
    --mark-provenance --pilot-detail --compact --no-plots
printf 'Smoke test complete. See %s/run-status.csv and %s/summary.csv.\n' "$out" "$out"
