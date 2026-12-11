#!/usr/bin/env bash
source "$(dirname -- "${BASH_SOURCE[0]}")/common.sh"
usage="Usage: $0 [output-directory] [--require-cpp]"
if [[ ${1:-} == --help || ${1:-} == -h ]]; then printf '%s\n' "$usage"; exit; fi
[[ $# -le 2 && ( $# -lt 2 || $2 == --require-cpp ) ]] || fail "$usage"

out=${1:-mix/output/validation-tests}
prepare_output "$out"
mkdir -- "$out"

python3 -m unittest discover -s analysis/tests -v 2>&1 | tee "$out/python-tests.log"

export LD_LIBRARY_PATH="$(realpath -m -- "$build")${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
for runner in "$build"/utils/ns3.19-test-runner-*; do
    [[ -x "$runner" ]] || continue
    suites=$("$runner" --list)
    if grep -Fxq devices-point-to-point <<< "$suites"; then
        "$runner" --suite=devices-point-to-point --verbose 2>&1 | tee "$out/cpp-tests.log"
        printf 'Validation logs saved under %s/.\n' "$out"
        exit
    fi
done
message="C++ suite unavailable. Rebuild with --build-arg ENABLE_TESTS=1 as described in README.md."
if [[ ${2:-} == --require-cpp ]]; then fail "$message See $out/python-tests.log."; fi
printf '%s\n' "$message"
printf 'Python test log saved to %s/python-tests.log.\n' "$out"
