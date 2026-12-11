#!/usr/bin/env bash
# Run from the ns-3.19 directory.
set -euo pipefail

out=${1:?Usage: bash analysis/rerun_profile_f_1us.sh OUTPUT_DIR [pilot|all]}
mode=${2:-all}
build=$(realpath "${PROFILE_F_BUILD:-build}")
workers=${PROFILE_F_WORKERS:-2}
umask 022

if [[ $mode != pilot && $mode != all ]]; then
  printf 'Mode must be pilot or all.\n' >&2
  exit 2
fi

inputs=(
  "$build/scratch/network-load-balance"
  "$build"/libns3.19-*.so
  config/profile_f_{topology,scenario,hotspot,no_background}.txt
  analysis/run_profile_f.py
  analysis/common/{profile_f_compact,profile_f_metrics,study_common}.py
  analysis/rerun_profile_f_1us.sh
)
if [[ -f "$out/build-and-inputs.sha256" ]]; then
  if [[ "$build" != "$(cat "$out/build-path.txt")" ]]; then
    printf 'Use the same build as the pilot.\n' >&2
    exit 2
  fi
  sha256sum --check --quiet "$out/build-and-inputs.sha256"
else
  mkdir -p "$(dirname "$out")"
  mkdir "$out"
  if command -v git >/dev/null && git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    git rev-parse HEAD > "$out/checkout-head.txt"
    git status --short > "$out/checkout-status.txt"
  else
    printf '%s\n' "${SIMULATOR_SOURCE_REVISION:-unknown}" > "$out/checkout-head.txt"
    printf 'Image source tree state: %s\n' "${SIMULATOR_SOURCE_TREE_STATE:-unknown}" > "$out/checkout-status.txt"
  fi
  printf '%s\n' "$build" > "$out/build-path.txt"
  sha256sum "${inputs[@]}" > "$out/build-and-inputs.sha256"
fi

run_batch() {
  local chunk=$1 seed=$2
  local dest="$out/bytes-$chunk/seed-$seed"
  if [[ -f "$dest/.batch-completed" ]]; then
    return
  fi
  python3 -m analysis.run_profile_f \
    --build "$build" --output "$dest" \
    --seed "$seed" --chunk "$chunk" \
    --dcqcn-alpha-interval-us 1 \
    --skew-rank 1 --skew-ns 250000 \
    --background-bytes 8388608 --background-start-ns 9950000 \
    --scenarios clean hotspot skew both \
    --treatments dcqcn symphony conweave \
      conweave-symphony conweave-symphony-separated \
      conweave-symphony-egress conweave-symphony-egress-separated \
      conweave-symphony-egress-alpha conweave-symphony-egress-alpha-separated \
      symphony-egress-alpha \
    --workers "$workers" --timeout 120 \
    --mark-provenance --pilot-detail --compact --no-plots
  touch "$dest/.batch-completed"
}

run_batch 4194304 1
if [[ $mode == all ]]; then
  for chunk in 524288 1048576 2097152 4194304; do
    for seed in {1..10}; do
      run_batch "$chunk" "$seed"
    done
  done
fi
sha256sum --check --quiet "$out/build-and-inputs.sha256"
printf 'Results directory: %s\n' "$out"
