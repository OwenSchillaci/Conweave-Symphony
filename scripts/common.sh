# Shared setup for the submission scripts.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

build=${NS3_BUILD:-build}

fail() {
    printf 'Error: %s\n' "$*" >&2
    exit 1
}

require_simulator() {
    [[ -x "$build/scratch/network-load-balance" ]] || \
        fail "Simulator missing at $build/scratch/network-load-balance. Build the Docker image or set NS3_BUILD."
}

require_file() {
    [[ -r "$1" ]] || fail "Missing input $1. From Docker, mount the repository's results directory as shown in README.md."
}

prepare_output() {
    [[ $1 != *[[:space:]]* ]] || fail "Choose an output path without spaces: $1"
    [[ ! -e $1 && ! -L $1 ]] || fail "Output already exists: $1. Choose a different directory."
    mkdir -p -- "$(dirname -- "$1")"
    printf 'Output directory: %s\n' "$1"
}
