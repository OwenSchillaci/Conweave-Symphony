#!/usr/bin/env bash
source "$(dirname -- "${BASH_SOURCE[0]}")/common.sh"
usage="Usage: $0 [output-directory] [full|smoke]"
if [[ ${1:-} == --help || ${1:-} == -h ]]; then printf '%s\n' "$usage"; exit; fi
[[ $# -le 2 ]] || fail "$usage"

out=${1:-mix/output/figure4-1us}
case ${2:-full} in
    full) chunk=8000000; modes=(off on); duration="about 80 minutes" ;;
    smoke) chunk=65536; modes=(off on); duration="about 40 seconds" ;;
    *) fail "$usage" ;;
esac
require_simulator
prepare_output "$out"

printf 'Running dedicated-rail Figure 4 at 1 µs DCQCN, %s in our measurements.\n' "$duration"
mkdir -- "$out"
python3 -m analysis.historical.symphony.run_symphony_figure4 \
    --build "$build" --output "$out" --dedicated-rails --chunk "$chunk" \
    --seeds 1 --modes "${modes[@]}" --dcqcn-alpha-interval-us 1 --workers 1
printf 'Figure 4 complete. See %s/dedicated-rails/bytes-%s/.\n' "$out" "$chunk"
