#!/usr/bin/env bash
source "$(dirname -- "${BASH_SOURCE[0]}")/common.sh"
usage="Usage: $0 [output-directory]"
if [[ ${1:-} == --help || ${1:-} == -h ]]; then printf '%s\n' "$usage"; exit; fi
[[ $# -le 1 ]] || fail "$usage"

out=${1:-mix/output/submission-figures}
data=results/submission
f4="$data/figure4-1us/dedicated-rails/bytes-8000000"
pf="$data/profile-f-1us"
require_file "$f4/trace-summary.json"
require_file "$f4/uplink-service.csv"
require_file "$pf/mechanism-metrics.csv"
require_file "$data/profile-f-feedback-1us/provenance.json"
require_file results/final-evaluation/implementation-validation/ordering/packet-timelines.csv
prepare_output "$out"
mkdir -- "$out"

cp -R -- "$data/figure4-1us" "$out/figure4-primary"
python3 -m analysis.historical.symphony.run_symphony_figure4 \
    --output "$out/figure4-primary" --dedicated-rails --chunk 8000000 --plot-only --primary-only
python3 -m analysis.diagnostics.plot_figure4_egress "$f4/seed-1/egress" \
    --reference "$f4/seed-1" --output "$out/figure4-egress"
python3 -m analysis.diagnostics.plot_figure4_marking_scope "$f4/trace-summary.json" \
    --output "$out/figure4-locality"
python3 -m analysis.plot_figure4_diagnostics "$f4/uplink-service.csv" "$out/figure4-uplink" --saved-uplink
python3 -m analysis.plot_profile_f_alpha1us --report-only --saved "$pf/mechanism-metrics.csv" \
    "$out/profile-f-matrix"
python3 -m analysis.diagnostics.plot_profile_f_feedback "$data/profile-f-feedback-1us" \
    "$out/profile-f-feedback"
python3 -m analysis.plot_final_evaluation_redesign --ordering-only --output "$out/validation"
printf 'PDF, PNG, and CSV files saved under %s/.\n' "$out"
