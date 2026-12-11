#!/usr/bin/env bash
source "$(dirname -- "${BASH_SOURCE[0]}")/common.sh"
usage="Usage: $0 [figure4|figure4-locality|profile-f-locality] [output-directory]"
if [[ ${1:-} == --help || ${1:-} == -h ]]; then printf '%s\n' "$usage"; exit; fi
[[ $# -le 2 ]] || fail "$usage"

mode=${1:-figure4}
case "$mode" in
    figure4) duration="about 44 minutes" ;;
    figure4-locality) duration="about 16 minutes of simulator CPU time" ;;
    profile-f-locality) duration="roughly a minute, plus probe build time" ;;
    *) fail "$usage" ;;
esac
out=${2:-mix/output/egress-$mode}
reference=results/submission/figure4-1us/dedicated-rails/bytes-8000000/seed-1
require_simulator
if [[ $mode == figure4 || $mode == figure4-locality ]]; then
    require_file "$reference/on/scenario.txt"
fi
prepare_output "$out"
mkdir -- "$out"

printf 'Reproducing %s at 1 µs DCQCN, %s in our measurements.\n' "$mode" "$duration"
case "$mode" in
    figure4)
        python3 -m analysis.diagnostics.run_figure4_egress \
            --build "$build" --reference "$reference" --output "$out/run"
        python3 -m analysis.diagnostics.plot_figure4_egress "$out/run" \
            --reference "$reference" --output "$out/figures"
        ;;
    figure4-locality)
        bash analysis/diagnostics/replay_figure4_valley.sh "$build" "$reference/on" "$out/replay"
        python3 -m analysis.diagnostics.analyze_figure4_valley \
            "$out/replay" "$reference/on" "$out/analysis"
        python3 -m analysis.diagnostics.plot_figure4_marking_scope \
            "$out/analysis/trace-summary.json" --output "$out/figures"
        ;;
    profile-f-locality)
        python3 -m analysis.diagnostics.build_profile_f_queue_probe \
            --base-build "$build" --headers "${NS3_HEADERS:-$build}" --output "$out/probe"
        LD_LIBRARY_PATH="$(realpath -- "$build")${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \
            python3 -m analysis.run_profile_f --build "$out/probe" --output "$out/replays" \
                --seed 1 --chunk 4194304 --dcqcn-alpha-interval-us 1 \
                --scenarios clean hotspot skew both --treatments conweave-symphony \
                --mark-provenance --pilot-detail --no-plots
        python3 -m analysis.plot_profile_f_marking_scope "$out"
        ;;
esac
printf 'Egress reproduction complete. See %s/.\n' "$out"
