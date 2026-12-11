# Implementation

This project extends the ConWeave ns-3.19 simulator. The [reproduction
guide](reproduction.md) describes its experimental settings and the [dataset
guide](../results/README.md) defines the exported metrics.

| Files | Responsibility |
| --- | --- |
| [scratch/network-load-balance.cc](../scratch/network-load-balance.cc), [profile-f.h](../scratch/profile-f.h), [figure4-telemetry.h](../scratch/figure4-telemetry.h), [figure4-collective.h](../scratch/figure4-collective.h) | Scenario parsing, ACK-driven ring scheduling, Figure 4 rail bindings, pinned background flows, optional trace sinks, and the historical manifest scheduler. |
| [rdma-driver.cc](../src/point-to-point/model/rdma-driver.cc), [rdma-hw.cc](../src/point-to-point/model/rdma-hw.cc), [rdma-queue-pair.h](../src/point-to-point/model/rdma-queue-pair.h), [ring-progress-tag.h](../src/point-to-point/model/ring-progress-tag.h) | Per-transfer QPs, packet metadata, ACK/CNP handling, and sender pacing. |
| [switch-node.cc](../src/point-to-point/model/switch-node.cc), [switch-mmu.cc](../src/point-to-point/model/switch-mmu.cc), [qbb-net-device.cc](../src/point-to-point/model/qbb-net-device.cc) | Switching, queue admission, PFC, RED, Symphony, and egress queue tracking. |
| [conweave-routing.cc](../src/point-to-point/model/conweave-routing.cc), [conweave-voq.cc](../src/point-to-point/model/conweave-voq.cc), [ecn-mark-provenance-tag.cc](../src/point-to-point/model/ecn-mark-provenance-tag.cc) | Paths and NOTIFY processing, VOQ buffering, and cumulative marking causes. |
| [flow-id-num-tag.cc](../src/network/model/flow-id-num-tag.cc), [point-to-point/wscript](../src/point-to-point/wscript), [point-to-point-test.cc](../src/point-to-point/test/point-to-point-test.cc) | Flow-ID trace correlation, build registration, and C++ regression tests. |
| [config/](../config/), [scripts/](../scripts/), [analysis/](../analysis/) | Workload templates, experiment entry points, shared metric code, diagnostic probes, plots, and Python tests. Historical runners remain under `analysis/historical/`. |

The upstream routing models also include
[Conga](../src/point-to-point/model/conga-routing.cc) and
[LetFlow](../src/point-to-point/model/letflow-routing.cc). The complete
upstream simulator and benchmark documentation is available at the
[base ConWeave revision](https://github.com/conweave-project/conweave-ns3/blob/236a801a00e35de9078635e04acae2f701c21ded/README.md).

## Collective scheduling

`RingJob` declares ranks in successor order. Each rank issues one
outgoing transfer per logical step. An `N`-rank ring has `N−1`
reduce-scatter and `N−1` all-gather steps. Step 0 is issued at launch.
Thereafter, the predecessor's full transfer ACK and the configured
rank-local processing delay make the next step ready. `RingStepReady()`
issues ready transfers in rank-local step order. Earlier outgoing transfers
can remain outstanding. `CompleteRingTransfer()` releases the next dependency
and logs collective completion after all transfers receive their final ACK.

Each issue creates a QP with independent congestion-control state. A NIC
round-robins eligible QPs at packet granularity, subject to pacing, window
limits, and PFC. Profile F shares one NIC per rank across that rank's
transfers. Figure 4 binds each ring to a different host NIC.

## Marking and feedback

The RNIC adds `RingProgressTag` with the collective ID and continuous step
index to data packets. The switch derives the PSN from the existing RDMA
byte offset and recognizes the final packet via `FlowStatTag`. These tags
add zero modeled wire bytes. At dequeue, Symphony estimates the earliest
step and its progress per collective per switch. It samples an outpacing
packet using the packet-to-reference PSN ratio scaled by its gain and
adaptive alpha. Any ordinary queue mark can also set CE.

The egress gate requires a queued packet from a strictly earlier step of the
same collective on the departing port. Queue accounting updates at enqueue
and dequeue. Local alpha adaptation counts all observed collective packets
in the denominator and counts an outpacing packet in the numerator only
when same-egress earlier-step traffic is queued. The local predicate is
evaluated independently of the marking draw. Symphony alpha is a
switch-side variable. DCQCN alpha is maintained separately on each QP.

The cumulative provenance bits identify queue, Symphony, or both causes.
At the destination ToR, shared CE lets either cause trigger an otherwise
eligible ConWeave NOTIFY. Separated CE requires a queue cause. The receiving
RNIC can echo CE from either cause in the ACK/NACK CNP flag. The sending
RNIC updates DCQCN state on its timers, which can combine multiple CNP
arrivals before a rate decrease.

For a detailed route trace, join `ECN_PROV_MARK` and `CW_PROV_RX` to
`CW_PROV_NOTIFY` by data UID, then join `CW_PROV_EXCLUDE` by NOTIFY UID.
Follow `CW_PROV_CANDIDATES` and `CW_PROV_PATH` by decision UID.
`CW_PROV_TX` confirms the path actually used for the same flow, epoch,
phase, and egress. A candidate exclusion alone does not establish a reroute.

## Model limits

The scheduler models byte delivery and dependencies with whole-chunk
ACKs. It abstracts computation as a delay and sends synthetic payloads.
The Figure 4 reconstruction uses one seed on the configured leaf–spine
fabric. The paper's exact RNIC configuration remains unknown. Profile F
uses one NIC per host and controlled, pinned background traffic.

The destination ToR buffers early new-path packets until the old-path
TAIL or an estimated release deadline. Early timeout releases can expose a
sequence gap to the RNIC. With IRN disabled, the receiver can NACK and the
sender retransmits from its cumulative ACK position. A gap can itself
generate a CNP. The archived byte-accounting audit covers selected
historical replays.
