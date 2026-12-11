# Reproduction

Follow the [README](../README.md) to build and start the container. Run the
commands below from the repository root. The scripts print their output
paths and refuse existing destinations. Set `NS3_BUILD` to select another
build and `PROFILE_F_WORKERS` to change sweep concurrency. Native figure
generation requires Python 3, NumPy, and Matplotlib. The Dockerfile pins the
analysis packages and supplies Python 2 for the legacy ns-3 build.

For recorded image provenance, pass
`--build-arg SOURCE_REVISION="$(git rev-parse HEAD)"` and
`--build-arg SOURCE_TREE_STATE=clean` when building a clean checkout.
For a dirty checkout, record that state and save the diff. The matrix launcher
always hashes the binary, libraries, and inputs. An AMD64 image can be
requested with `docker build --platform linux/amd64`.

## Figure 4

Figure 4 uses four concurrent rack-interleaved 32-rank rings, 32 hosts, four
ToRs, four spines, and a dedicated host NIC per ring. Links are 10 Gb/s with
1 µs propagation. Each transfer carries 8,000,000 bytes. ECMP routes are
matched at seed 1. DCQCN's alpha-update interval is explicitly 1 µs. Original
and egress-aware Symphony both use switch-wide adaptive alpha and gain 0.01.

| Command | Run and default output | Measured time |
| --- | --- | --- |
| `./scripts/reproduce_figure4.sh` | DCQCN and adaptive Symphony, `mix/output/figure4-1us/` | 38 and 41 minutes |
| `./scripts/reproduce_figure4.sh mix/output/figure4-smoke smoke` | Matched dedicated-rail pair at 64 KiB | About 40 seconds on the initial verification build |
| `./scripts/reproduce_egress.sh figure4` | Egress-gated Symphony, `mix/output/egress-figure4/` | 44 minutes |
| `./scripts/reproduce_egress.sh figure4-locality` | Original Symphony prefix with tracing, `mix/output/egress-figure4-locality/` | 956 seconds of archived simulator CPU time |

The locality replay deliberately stops at simulation time 1,611 ms. It
analyzes the 70 ms window from 1,530 to 1,600 ms **after collective launch**.
The script checks uplink, QP and CNP monitor hashes and the analyzer checks
the completed transfers against the canonical ledger. The egress run and
locality replay use the saved Figure 4 scenarios as references.

For individual simulator options, use
`python3 -m analysis.historical.symphony.run_symphony_figure4 --help`.
Use `--dedicated-rails --seeds 1 --chunk 8000000 --dcqcn-alpha-interval-us 1`
for this reconstruction. The full runs emit large logs before compression.

## Profile F

The eight-rank ring uses hosts `0,4,1,5,2,6,3,7` in order, with one NIC per
host on two ToRs and two spines. Links are 10 Gb/s with 1 µs propagation.
The collective starts at 10 ms. The four scenarios toggle these
perturbations independently.

- **Hotspot.** Hosts 8 and 9 each send 8 MiB to separate destinations,
  starting at 9.95 ms. Data is pinned through spine 14 and reply traffic
  follows the reverse path.
- **Rank skew.** Rank 1 waits 250 µs after each predecessor transfer ACK
  for its 13 dependent sends.

The [scenario template](../config/profile_f_scenario.txt) sets the 1,000-byte
RDMA data payload, ACK interval 1, RED map values 50/100 decimal kB with
maximum probability 0.2, and PFC. IRN is disabled. The run settings retain
40/16/80/1,000/500 µs ConWeave reply slack, flush slack, path pause, expiry,
and default VOQ wait. Symphony uses a 100 µs observation window with a 25%
adaptation threshold. DCQCN's 1 µs alpha interval is set separately.

The full sweep crosses 512 KiB, 1 MiB, 2 MiB, and 4 MiB with all four scenarios
and seeds 1–10. Each batch runs ten treatments. The ECMP selectors are
`dcqcn`, `symphony`, and `symphony-egress-alpha`. The ConWeave selectors are
`conweave` and `conweave-symphony`, with `-egress` or `-egress-alpha` for
the two changes and `-separated` for separated feedback on each Symphony
combination. The modified ECMP treatment changes both gating and alpha scope.

```bash
./scripts/reproduce_profile_f.sh
```

The archived sweep took about 2 h 54 min and used about 13 GiB. The output
is under `mix/output/profile-f-1us/bytes-*/seed-*/`. The 120 s timeout is
per simulator process. For one 40-case batch, use
`./scripts/reproduce_profile_f.sh mix/output/profile-f-pilot pilot`.
For manual changes, see `python3 -m analysis.run_profile_f --help`.
To analyze fresh runs, pass the raw sweep root in place of the saved CSV
in the figure command below and omit `--saved`.

### Feedback provenance replay

Use this detailed replay for the NOTIFY and forwarding figure.
Detailed events are required for joining a NOTIFY to a forwarding decision.

```bash
python3 -m analysis.run_profile_f --build build --output mix/output/feedback-replay \
  --chunk 524288 --seed 1 --dcqcn-alpha-interval-us 1 --scenarios clean hotspot skew both \
  --treatments conweave-symphony conweave-symphony-separated \
  --mark-provenance --pilot-detail --no-plots
python3 -m analysis.diagnostics.plot_profile_f_feedback \
  mix/output/feedback-replay mix/output/feedback-replay-figures
```

## Figures from saved data

```bash
bash scripts/generate_figures.sh
```

This command reads the [compact datasets](../results/README.md) and writes
PDFs, PNGs, and CSVs under `mix/output/submission-figures/`. It runs no
simulations. The table names the files relative to that output directory.
Use the three-curve figure in the report and the two-curve figure to
reproduce the original presentation comparison.

| Report evidence | Input | Plotting module | Output stem | Replay for new data |
| --- | --- | --- | --- | --- |
| Figure 4 reconstruction, slide 19 | Figure 4 `off/on/summary.json` | `analysis.historical.symphony.run_symphony_figure4` | `figure4-primary/dedicated-rails/bytes-8000000/figure4a` | Matched Figure 4 pair |
| Figure 4 marking locality, slide 20 | Figure 4 `trace-summary.json` | `analysis.diagnostics.plot_figure4_marking_scope` | `figure4-locality/marking-scope` | Figure 4 locality prefix |
| Figure 4 uplink utilization, slide 20 | Figure 4 `uplink-service.csv` | `analysis.plot_figure4_diagnostics` | `figure4-uplink/uplink-utilization` | Full-run uplink monitors |
| Combined Figure 4 with egress gate, slides 19 and 22 | Figure 4 `off/on/egress/summary.json` | `analysis.diagnostics.plot_figure4_egress` | `figure4-egress/figure4a-egress-gating` | Matched pair and egress run |
| Feedback separation, slide 30 | Profile F 1 µs matrix | `analysis.plot_profile_f_alpha1us` | `profile-f-matrix/feedback-separation` | Full matrix |
| Overall CCT, slide 32 | Profile F 1 µs matrix | Same | `profile-f-matrix/overall-cct` | Full matrix |
| ConWeave ablation, slide 33 | Profile F 1 µs matrix, 4 MiB | Same | `profile-f-matrix/conweave-ablation-4MiB` | Full matrix |
| Local-alpha paired comparisons, slide 31 | Profile F 1 µs matrix, 2 and 4 MiB for the pooled comparisons | Same | `profile-f-matrix/local-alpha-comparisons` | Full matrix |
| NOTIFY provenance and forwarding, slide 34 | Profile F 1 µs seed-1 provenance replays | `analysis.diagnostics.plot_profile_f_feedback` | `profile-f-feedback/feedback-provenance` | Eight detailed runs above |
| Receiver ordering, slide 36 | Historical packet timelines in `results/final-evaluation/implementation-validation/ordering/` | `analysis.plot_final_evaluation_redesign` | `validation/receiver-ordering` | Historical ordering audit |

The matrix emits seed-level paired data, scenario-level bootstrap summaries,
and `local-alpha-by-size.csv` with the pooled win counts. The feedback
renderer emits cause counts by ToR, an extracted table for ToR 13 in the
Both scenario, suppression inputs, and the first-candidate exclusion and
forwarding rows. The saved Figure 4 egress `comparison.csv` contains CCT
and overlap for all three treatments. Slide 35's packet chain is preserved
as `results/submission/validation/reroute-witness-55us.log`.
To trace the same kind of route decision, use the feedback replay command
with only `--scenarios both`. The historical witness uses
`--dcqcn-alpha-interval-us 55`. Its saved log contains the exact packet
and decision IDs.

To generate one figure group, run the matching command below. Choose a new
destination for `out` before repeating the group.

```bash
out=mix/output/individual-figures
mkdir "$out"
data=results/submission
f4="$data/figure4-1us/dedicated-rails/bytes-8000000"

cp -R "$data/figure4-1us" "$out/figure4-primary"
python3 -m analysis.historical.symphony.run_symphony_figure4 \
  --output "$out/figure4-primary" --dedicated-rails --chunk 8000000 --plot-only --primary-only
python3 -m analysis.diagnostics.plot_figure4_marking_scope "$f4/trace-summary.json" \
  --output "$out/figure4-locality"
python3 -m analysis.plot_figure4_diagnostics "$f4/uplink-service.csv" \
  "$out/figure4-uplink" --saved-uplink
python3 -m analysis.diagnostics.plot_figure4_egress "$f4/seed-1/egress" \
  --reference "$f4/seed-1" --output "$out/figure4-egress"
python3 -m analysis.plot_profile_f_alpha1us --report-only --saved \
  "$data/profile-f-1us/mechanism-metrics.csv" "$out/profile-f-matrix"
python3 -m analysis.diagnostics.plot_profile_f_feedback "$data/profile-f-feedback-1us" \
  "$out/profile-f-feedback"
python3 -m analysis.plot_final_evaluation_redesign --ordering-only --output "$out/validation"
```

For the raw Figure 4 uplink and QP diagnostics, omit `--saved-uplink` and
supply the full `seed-1/` run directory in place of the CSV.

## Tests

Use `./scripts/run_tests.sh` for the Python tests and the C++ suite when
available. For a test-enabled Docker build, run from the host:

```bash
docker build --build-arg ENABLE_TESTS=1 -t conweave-symphony-tests .
mkdir -p submission-output
docker run --rm --user "$(id -u):$(id -g)" \
  -v "$PWD/submission-output:/simulator/mix/output" \
  conweave-symphony-tests ./scripts/run_tests.sh mix/output/validation-with-cpp --require-cpp
```

Eight Python tests use optional full traces. If the original fixtures were
restored under the raw archive, set the following before invoking the test
script. These fixtures use the historical cadence.

```bash
fixtures="$PWD/results/final-evaluation/raw/analysis/figures"
export PROFILE_F_SHARED_CE_RESULTS="$fixtures/profile-f-provenance/both/conweave-symphony"
export PROFILE_F_PROVENANCE_RESULTS="$PROFILE_F_SHARED_CE_RESULTS"
export PROFILE_F_PROVENANCE_CONTROL="$fixtures/profile-f-provenance-control/both/conweave-symphony"
export PROFILE_F_SEPARATED_RESULTS="$fixtures/profile-f-five-treatment"
export PROFILE_F_SEPARATED_UNTRACED="$fixtures/profile-f-separated-untraced/both/conweave-symphony-separated"
./scripts/run_tests.sh mix/output/validation-traces
```

To recreate those fixtures, use `analysis.run_profile_f` with seed 1 and
explicit `--dcqcn-alpha-interval-us 55`. The shared pair uses `both`,
256 KiB, 2 MiB per background flow, and `conweave-symphony`. Enable
`--mark-provenance` in one run. The separated fixtures use 512 KiB and
the default background volume. Record all four scenarios with
`--mark-provenance --pilot-detail`, then replay `both` with only
`--pilot-detail`. Point the environment variables at the corresponding
run paths as above.

### Historical ordering audit

The five packet-audited cases below use 512 KiB and 55 µs DCQCN alpha
updates. These replays need a log-only probe build over the normal Waf
objects. The aggregate audit also uses the original 200-run archive.

```bash
python3 -m analysis.diagnostics.build_profile_f_ordering_probe \
  --base-build build --output mix/output/ordering-probe
export LD_LIBRARY_PATH="$PWD/build${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
common=(--build mix/output/ordering-probe --chunk 524288 --dcqcn-alpha-interval-us 55
        --mark-provenance --pilot-detail --no-plots)
out=mix/output/ordering-replay
python3 -m analysis.run_profile_f "${common[@]}" --output "$out/seed-2" \
  --seed 2 --scenarios hotspot --treatments conweave conweave-symphony-separated
python3 -m analysis.run_profile_f "${common[@]}" --output "$out/seed-5" \
  --seed 5 --scenarios both --treatments conweave-symphony
python3 -m analysis.run_profile_f "${common[@]}" --output "$out/seed-5-final" \
  --seed 5 --scenarios hotspot --treatments conweave-symphony
python3 -m analysis.run_profile_f "${common[@]}" --output "$out/seed-10" \
  --seed 10 --scenarios hotspot --treatments conweave-symphony
archive=results/final-evaluation/raw/analysis/figures
python3 -m analysis.diagnostics.analyze_profile_f_ordering \
  --sweep "$archive/profile-f-seeds-1-10" --seed-one "$archive/profile-f-five-treatment" \
  --probes "$out"
```

### Verification

The artifact checks used the existing simulator build. They completed the
five-treatment Profile F smoke, 64 KiB Figure 4 pair, and eight 1 µs
provenance cases. The 16 Python tests with full fixtures and the six targeted
C++ cases passed in the native verification setup. The figure workflow
generated ten PDF/PNG pairs from a clean export containing only the staged
files. Both uplink series were checked against the archived raw counters.
Docker daemon access was unavailable for a fresh build. The full-size runs
are checked against the saved ledgers and configurations.

The original ConWeave FCT and queue benchmarks still use `autorun.sh` or
`python3 run.py --topo leaf_spine_128_100G_OS2 --lb fecmp` from a separate
checkout. Their setup, plot windows, output format, and attribution are
preserved in the [upstream README](https://github.com/conweave-project/conweave-ns3/blob/236a801a00e35de9078635e04acae2f701c21ded/README.md).
