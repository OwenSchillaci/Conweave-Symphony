#!/usr/bin/env bash
source "$(dirname -- "${BASH_SOURCE[0]}")/common.sh"
usage="Usage: $0 [output-directory] [all|pilot]"
if [[ ${1:-} == --help || ${1:-} == -h ]]; then printf '%s\n' "$usage"; exit; fi
[[ $# -le 2 ]] || fail "$usage"

out=${1:-mix/output/profile-f-1us}
mode=${2:-all}
case "$mode" in
    all) printf 'The 1,600-run Profile F evaluation took about 3 hours and used 13 GiB.\n' ;;
    pilot) printf 'Running the 40-case Profile F pilot at 4 MiB, seed 1.\n' ;;
    *) fail "$usage" ;;
esac
require_simulator
prepare_output "$out"
PROFILE_F_BUILD="$build" bash analysis/rerun_profile_f_1us.sh "$out" "$mode"
