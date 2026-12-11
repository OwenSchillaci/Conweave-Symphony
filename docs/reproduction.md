# Reproduction

Follow the [README](../README.md) to build and start the Docker container. Run the following commands from the repository root.

The reproduction scripts print their output directories and require destinations that do not already exist.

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

### Feedback provenance replay

Use this replay to record the packet and routing events needed for the
NOTIFY and forwarding figure.

```bash
python3 -m analysis.run_profile_f --build build --output mix/output/feedback-replay \
  --chunk 524288 --seed 1 --dcqcn-alpha-interval-us 1 --scenarios clean hotspot skew both \
  --treatments conweave-symphony conweave-symphony-separated \
  --mark-provenance --pilot-detail --no-plots
python3 -m analysis.diagnostics.plot_profile_f_feedback \
  mix/output/feedback-replay mix/output/feedback-replay-figures
```

For the historical routing witness, use the same replay with `--scenarios
both` and `--dcqcn-alpha-interval-us 55`. The original packet and decision
IDs are in `results/submission/validation/reroute-witness-55us.log`.

## Figures from saved data

```bash
bash scripts/generate_figures.sh
```

This command reads the [compact datasets](../results/README.md) and writes
PDFs, PNGs, and CSVs under `mix/output/submission-figures/` without running
simulations. The table lists paths relative to that directory. Figure
generation outside Docker requires Python 3, NumPy, and Matplotlib.

| Figure | Saved dataset | Output stem |
| --- | --- | --- |
| Figure 4 reconstruction | Figure 4 pair | `figure4-primary/dedicated-rails/bytes-8000000/figure4a` |
| Symphony marking locality | Figure 4 locality replay | `figure4-locality/marking-scope` |
| ToR uplink utilization | Figure 4 uplink counters | `figure4-uplink/uplink-utilization` |
| Figure 4 with egress gating | Figure 4 pair and egress run | `figure4-egress/figure4a-egress-gating` |
| Feedback separation | Profile F matrix | `profile-f-matrix/feedback-separation` |
| Overall CCT | Profile F matrix | `profile-f-matrix/overall-cct` |
| ConWeave ablation | Profile F matrix | `profile-f-matrix/conweave-ablation-4MiB` |
| Local-alpha comparisons | Profile F matrix | `profile-f-matrix/local-alpha-comparisons` |
| NOTIFY provenance and forwarding | Profile F feedback replays | `profile-f-feedback/feedback-provenance` |
| Receiver ordering | Historical ordering audit | `validation/receiver-ordering` |

The Profile F matrix writes `*-paired-cct.csv`, `*-paired-summary.csv`,
and `local-alpha-by-size.csv`. The feedback plotter writes
`notify-by-cause.csv`, `notify-both-tor13.csv`, `forwarding-summary.csv`,
and `symphony-exclusion-decisions.csv`. The saved Figure 4 egress run includes
`comparison.csv` for CCT and step overlap.

## Figures from new runs

### Figure 4 plots

`reproduce_figure4.sh` plots step overlap as part of the run. After the full
run, use its output directory to generate the report's two-curve plot and
the uplink, step completion, and QP diagnostics.

```bash
run=mix/output/figure4-1us
python3 -m analysis.historical.symphony.run_symphony_figure4 \
  --output "$run" --dedicated-rails --chunk 8000000 --plot-only --primary-only
python3 -m analysis.plot_figure4_diagnostics \
  "$run/dedicated-rails/bytes-8000000/seed-1" "$run/diagnostics"
```

`reproduce_egress.sh figure4-locality` plots marking locality from its replay.
`reproduce_egress.sh figure4` plots the new egress run against the saved
pair. The command below uses the newly executed pair for the three-curve
figure.

```bash
python3 -m analysis.diagnostics.plot_figure4_egress mix/output/egress-figure4/run \
  --reference mix/output/figure4-1us/dedicated-rails/bytes-8000000/seed-1 \
  --output mix/output/figure4-1us/egress-comparison
```

### Profile F plots

From the completed 1,600-run sweep, generate the four main Profile F
figures and their CSVs. Pass the sweep root containing the `bytes-*`
directories.

```bash
python3 -m analysis.plot_profile_f_alpha1us --report-only \
  mix/output/profile-f-1us mix/output/profile-f-1us-figures
```
