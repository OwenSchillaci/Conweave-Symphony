# Datasets and metrics

Use `results/submission/` for the report's 1 µs DCQCN evaluation. The compact
inputs support figure regeneration on a fresh clone. See
[figure commands and filenames](../docs/reproduction.md#figures-from-saved-data).

| Dataset | Compact inputs under `results/` | Original input and scope |
| --- | --- | --- |
| Figure 4 reconstruction and egress gate | `submission/figure4-1us/dedicated-rails/bytes-8000000/seed-1/{off,on,egress}/` | `symphony-figure4-alpha1us-20261203-154114/dedicated-rails/bytes-8000000/seed-1/` for `off/on`, and `mix/output/figure4-egress-b4468b_3/` for egress gating. Seed 1, matched ECMP routes, dedicated rails. The saved late-start run is supplementary. |
| Figure 4 locality | `submission/figure4-1us/dedicated-rails/bytes-8000000/trace-summary.json` | `mix/output/figure4-valley.9fCgvs/`. Original Symphony, 1,530–1,600 ms after launch. The compact baseline retains the transfer ledger and monitor-window hashes for the replay. |
| Figure 4 uplink utilization | `submission/figure4-1us/dedicated-rails/bytes-8000000/uplink-service.csv` | The `diagnostics/uplink-service.csv` extract of the canonical runs above, filtered to DCQCN and original Symphony. |
| Profile F matrix | `submission/profile-f-1us/{runs.csv,run-status.csv,mechanism-metrics.csv,effective-configs.json}` | `profile-f-alpha1us-20261202-201553/` and `profile-f-alpha1us-analysis/`. Ten treatments, four chunk sizes, four scenarios, seeds 1–10. Exactly 1,600 completed cases. |
| Profile F feedback provenance | `submission/profile-f-feedback-1us/` | Eight detailed replays of the original shared and separated combinations, 512 KiB, seed 1, all four scenarios. Compact gzip logs retain mark and routing events. Each replay matches its 1 µs matrix cell on CCT and the counters listed in `provenance.json`. |
| Historical routing and ordering validation | `submission/validation/reroute-witness-55us.log`, `final-evaluation/mechanism-analysis/mark-provenance/symphony-exclusion-decisions.csv`, and `final-evaluation/implementation-validation/{ordering,original-sweep}/` | The witness comes from `analysis/figures/profile-f-five-treatment/both/conweave-symphony/`. The byte-accounting audit uses the original 200-run, 512 KiB evaluation and five traced replays. |

## Presentation source checks

| Slides | Source status |
| --- | --- |
| 19, 20, 22 | Canonical 1 µs Figure 4 datasets above. Use the three-curve figure for the report's combined reconstruction and egress comparison. |
| 30–33 | The presentation used the earlier 55 µs matrix. Regenerate the feedback, local-alpha, overall CCT, and ablation comparisons from the 1 µs matrix above. |
| 34 | The presentation cites `mix/output/a4-trace-5vcvdp`, which is absent locally. The displayed table values match both ToRs combined in the archived 55 µs pilot despite its ToR 13 label. The report artifact supplies 1 µs counts and distinguishes the all-ToR plot from the ToR 13 table. |
| 35–36 | Preserve as historical 55 µs validation. The reroute witness and ordering tables are separate from the 1,600-run performance matrix. |

The older 55 µs performance matrix and sensitivity studies are under
`results/final-evaluation/`. Keep their interval and reused control IDs
when analyzing them. Earlier pilots, alternative Figure 4 fabrics, and
other standalone runs remain in their original locations. Raw copies
under `results/final-evaluation/raw/` are available in research checkouts
that retain them.

## Provenance and verification

The 1 µs matrix retains its archived checkout head, dirty-tree status,
binary and library hashes, and effective settings. The exact source
revision of the built binary is unavailable. The eight provenance replays
retain their captured hashes. The Figure 4 egress run records its
executable hash. The exact binary hashes and source revisions of its
DCQCN and original-Symphony controls are unknown. Absolute paths in
saved metadata identify the original environment. The runners resolve
fresh output paths.

The matrix validation checked 179,200 transfer records and 166,400
dependency releases. Ordering validation checked the modeled byte
delivery of 570 QPs in the selected historical replays. Completion
ledgers and sequence-gap counters are available for the current matrix.
The complete matrix lacks packet-by-packet byte audits. The
[verification record](../docs/reproduction.md#verification) details the
artifact checks and remaining build limitation.

Verify the compact inputs with:

```bash
cd results/submission
sha256sum --check checksums.sha256
```

The historical checksum manifest describes an older snapshot and
includes some legacy gallery files absent from the submission checkout.

## Metrics

- **CCT** runs from collective launch to the final transfer ACK. Step
  overlap counts distinct logical steps with at least one issued and
  unacknowledged transfer. Use half-open issue-to-ACK intervals.
- **Paired CCT gain** is `100 × (1 − variant CCT / baseline CCT)`.
  Pair by chunk, scenario, and seed. Per-cell intervals are pointwise
  95% percentile bootstrap intervals from 10,000 matched resamples.
  Local-alpha summaries pool the four scenarios within a size and policy
  with 40 pairs. Wins count strictly positive gains.
- **Uplink utilization** differences cumulative wire bytes on the 16
  ToR-to-spine links, sampled every 10 µs, then bins the series in 25 ms.
  The denominator is their aggregate 160 Gb/s capacity. The Profile F
  mechanism table instead measures collective-data utilization on four
  uplinks over the CCT window.
- **Marking locality** counts individual applied Symphony decisions
  at each switch egress. The same packet may appear at multiple hops.
  Earlier demand means at least one lower-step packet from the same
  collective queued at that port after the marked packet's dequeue.
  The snapshot cannot establish future demand or a mark's effect.
- **NOTIFY provenance** uses cumulative causes at the destination ToR.
  The forwarding summary distinguishes exclusions installed by NOTIFYs,
  blocked first candidates, and path changes confirmed by transmission.
  The percentage over reroutes uses all forwarded reroutes in that run.
- **Sender pacing** averages the configured QP rate weighted by packet
  count. Queue measurements are departure samples.
  Last-CNP-to-ACK includes useful transmission and ACK delay.
