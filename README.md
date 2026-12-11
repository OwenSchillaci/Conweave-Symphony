# Separating Synchronization and Congestion Feedback in Datacenter Networks

This CSE 589 project extends the ConWeave ns-3.19 simulator to study how
ConWeave routing and Symphony synchronization interact during ring AllReduce.
It includes separated routing feedback, egress-aware Symphony marking, and
local alpha adaptation. The final experiments use a **1 µs DCQCN alpha-update
interval**.

## 1. Clone and start Docker

```bash
git clone https://github.com/OwenSchillaci/Conweave-Symphony.git
cd Conweave-Symphony
docker build -t conweave-symphony .
mkdir -p submission-output
docker run --rm -it --user "$(id -u):$(id -g)" \
  -v "$PWD/submission-output:/simulator/mix/output" \
  -v "$PWD/results:/simulator/results:ro" \
  conweave-symphony
```

Run the remaining commands inside the container. The scripts write to
`mix/output/` in the container and the files appear in
`submission-output/` on your host.

## 2. Try a smoke test

```bash
./scripts/smoke_test.sh
```

This runs five small Profile F cases. Expect five completed rows in
`mix/output/smoke-test/run-status.csv`.

## 3. Regenerate the figures from saved data

```bash
./scripts/generate_figures.sh
```

Start here if you want to inspect the results. This reads the saved datasets
and writes the report figures and tables to `mix/output/submission-figures/`
without running simulations. On your host, open
`submission-output/submission-figures/`. [Datasets and metrics](results/README.md)

## 4. Rerun the experiments

These commands run new simulations. Timings are approximate measurements
from the original runs.

| Command | Experiment | Time |
| --- | --- | --- |
| `./scripts/reproduce_figure4.sh` | Dedicated-rail Figure 4, DCQCN and adaptive Symphony | 80 minutes |
| `./scripts/reproduce_egress.sh` | Egress-gated Figure 4 | 44 minutes |
| `./scripts/reproduce_profile_f.sh` | Full 1,600-run Profile F evaluation | 3 hours, about 13 GiB |

Each script prints its output directory and requires a new destination.
The [reproduction guide](docs/reproduction.md) gives the workload settings,
diagnostic replay commands, and figure filenames. The
[implementation guide](docs/implementation.md) maps the simulator source and
describes the model's limitations.

## 5. Run the tests

```bash
./scripts/run_tests.sh
```

The script runs Python checks and runs the C++ suite when the image was
built with tests enabled. The [validation guide](docs/reproduction.md#tests)
explains how to enable C++ tests and supply the optional trace fixtures.

## References and credits

- Song et al., *Network Load Balancing with In-network Reordering Support for
  RDMA*, SIGCOMM 2023. [Paper](https://doi.org/10.1145/3603269.3604849) · [ConWeave simulator](https://github.com/conweave-project/conweave-ns3)
- Jin et al., *Symphony: Taming Step Misalignments in the Network for Ring-based
  Collective Operations*. [Paper](https://arxiv.org/abs/2604.16880v1)
- The base simulator credits the HPCC RDMA NIC model and the KAIST shared-buffer
  and IRN implementations. [HPCC](https://github.com/alibaba-edu/High-Precision-Congestion-Control) · [KAIST RDMA simulator](https://github.com/kaist-ina/ns3-tlt-rdma-public)

[Simulator license](LICENSE) · [Authors](AUTHORS) · [Original ConWeave notice](docs/conweave-license.txt)
