# Datasets and metrics

Use `results/submission/` for the canonical **1 µs DCQCN alpha-update**
evaluation. The committed datasets support figure regeneration on a fresh
clone. See the [figure guide](../docs/reproduction.md#figures-from-saved-data).

## Canonical datasets

| Dataset | Repository-relative location | Description |
| --- | --- | --- |
| Figure 4 reconstruction and egress gating | [`results/submission/figure4-1us/`](submission/figure4-1us/) | Dedicated rails, seed 1, 8,000,000-byte transfers. The `off`, `on`, and `egress` summaries use matched ECMP routes. |
| Figure 4 marking locality | [`results/submission/figure4-1us/dedicated-rails/bytes-8000000/trace-summary.json`](submission/figure4-1us/dedicated-rails/bytes-8000000/trace-summary.json) | Original Symphony, 1,530–1,600 ms after collective launch. |
| Figure 4 uplink utilization | [`results/submission/figure4-1us/dedicated-rails/bytes-8000000/uplink-service.csv`](submission/figure4-1us/dedicated-rails/bytes-8000000/uplink-service.csv) | Binned ToR uplink counters for DCQCN and original Symphony. |
| Profile F evaluation | [`results/submission/profile-f-1us/`](submission/profile-f-1us/) | All 1,600 runs across ten treatments, four chunk sizes, four scenarios, and seeds 1–10. Contains per-run metrics, completion status, and effective settings. |
| Profile F feedback provenance | [`results/submission/profile-f-feedback-1us/`](submission/profile-f-feedback-1us/) | Eight detailed 512 KiB, seed-1 replays of original Symphony with shared or separated ConWeave feedback across all four scenarios. |

## Historical datasets

The **55 µs DCQCN alpha-update** performance matrix is archived under
[`results/final-evaluation/main-evaluation/`](final-evaluation/main-evaluation/).
Use the 1 µs matrix above for the final performance figures. The 55 µs
[routing witness](submission/validation/reroute-witness-55us.log) and
[receiver ordering audit](final-evaluation/implementation-validation/ordering/)
provide supporting validation evidence from the earlier 512 KiB experiments.
