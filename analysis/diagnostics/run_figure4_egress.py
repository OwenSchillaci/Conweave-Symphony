"""Run the seed-1 Figure 4 egress-gating ablation with switch-wide Symphony alpha."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

from analysis.common.profile_f_metrics import write_csv
from analysis.common.study_common import OUTPUT_KEYS, ROOT
from analysis.historical.symphony.run_symphony_figure4 import inspect

REFERENCE = Path("results/submission/figure4-1us/"
                 "dedicated-rails/bytes-8000000/seed-1")


def prepare_scenario(reference, output):
    source = reference / "on"
    lines = (source / "scenario.txt").read_text().splitlines()
    options = dict(line.split(maxsplit=1) for line in lines if line.strip())
    expected = {"LB_MODE": "0", "CC_MODE": "1", "RANDOM_SEED": "1",
                "RING_DEDICATED_RAILS": "1", "RING_CHUNK_BYTES": "8000000",
                "RING_FIGURE4": "2", "RING_FIGURE4_LATE": "0", "SYMPHONY_MODE": "2",
                "ALPHA_RESUME_INTERVAL": "1", "SYMPHONY_ADAPTIVE_ALPHA": "1"}
    for key, value in expected.items():
        if options.get(key) != value:
            raise ValueError(f"Unexpected archived {key}: {options.get(key)}")
    changes = {"SYMPHONY_MODE": "3", "SYMPHONY_EGRESS_ALPHA": "0",
               "RING_FIGURE4_WORKLOAD_TELEMETRY": "1"}
    config = []
    for line in lines:
        key = line.split(maxsplit=1)[0] if line.strip() else ""
        if key in changes:
            continue
        if key in OUTPUT_KEYS:
            line = f"{key} {output / Path(options[key]).name}"
        config.append(line)
    config.extend(f"{key} {value}" for key, value in changes.items())
    flow_name = Path(options["FLOW_INPUT_FILE"]).name
    shutil.copyfile(source / flow_name, output / flow_name)
    scenario = output / "scenario.txt"
    scenario.write_text("\n".join(config) + "\n")
    return scenario


def total_uplink_bytes(result):
    return {(p["node"], p["port"]): p["bytes"] for p in result["rail_ports"]
            if 32 <= p["node"] <= 35 and 33 <= p["port"] <= 36}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, default=Path("build"))
    parser.add_argument("--reference", type=Path, default=REFERENCE,
                        help="archived seed-1 directory containing off and on")
    parser.add_argument("--output", type=Path, help="new directory for the egress-gated run")
    args = parser.parse_args()
    build, reference = args.build.resolve(), args.reference.resolve()
    executable = build / "scratch/network-load-balance"
    if not os.access(executable, os.X_OK):
        parser.error(f"Missing executable: {executable}")
    archived = {mode: json.loads((reference / mode / "summary.json").read_text())
                for mode in ("off", "on")}
    root = ROOT / "mix/output"
    if args.output:
        out = args.output.resolve()
        out.mkdir(parents=True)
    else:
        root.mkdir(parents=True, exist_ok=True)
        out = Path(tempfile.mkdtemp(prefix="figure4-egress-", dir=root))
    config = prepare_scenario(reference, out)
    print(f"Full seed-1 run. Output: {out}", flush=True)
    env = os.environ.copy()
    env["LD_LIBRARY_PATH"] = os.pathsep.join(filter(None, [str(build), env.get("LD_LIBRARY_PATH")]))
    log = out / "collective.log"
    start = time.perf_counter()
    (out / "run-inputs.json").write_text(json.dumps({
        "reference": str(reference), "build": str(executable),
        "executable_sha256": hashlib.sha256(executable.read_bytes()).hexdigest(),
        "treatment": "egress-gated Symphony, switch-wide alpha",
    }, indent=2) + "\n")
    with log.open("w") as stream:
        subprocess.run([str(executable), str(config)], cwd=ROOT, env=env, stdout=stream,
                       stderr=subprocess.STDOUT, check=True)
    wall = time.perf_counter() - start
    result = inspect(log, 8_000_000, "egress")
    if not result["routes"] or any(result["routes"] != r["routes"] for r in archived.values()):
        raise ValueError(f"Matched ECMP path verification failed. See {log}")
    per_port = total_uplink_bytes(result)
    if len(per_port) != 16:
        raise ValueError(f"Expected 16 uplink counters. See {log}")
    matched_wire_bytes = all(per_port == total_uplink_bytes(r) for r in archived.values())
    if not matched_wire_bytes:
        print("Uplink wire-byte totals differ from the archive. The observed totals are in comparison.csv.")
    for port in result["rail_ports"]:
        port["utilization"] = port["bytes"] * 8 / (10 * result["cct_ns"])
    result.update(seed=1, mode="egress", rail_layout="dedicated", wall_seconds=wall,
                  reference=str(reference), matched_uplink_wire_bytes=matched_wire_bytes)
    with log.open("rb") as src, gzip.open(out / "collective.log.gz", "wb", compresslevel=2) as dst:
        shutil.copyfileobj(src, dst)
    (out / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    log.unlink()
    comparison = []
    for mode, r in {**archived, "egress": result}.items():
        timeline = r["timeline"]
        integral = sum((end - start) * active
                       for (start, active), (end, _) in zip(timeline, timeline[1:]))
        comparison.append(dict(mode=mode, cct_ms=r["cct_ns"]/1e6, peak_steps=r["peak_steps"],
                               mean_active_steps=integral/r["cct_ns"], symphony_marks=r["marks"],
                               uplink_wire_bytes=sum(total_uplink_bytes(r).values())))
    write_csv(out / "comparison.csv", comparison)
    print((out / "comparison.csv").read_text(), end="")
    print(f"Saved to {out}")


if __name__ == "__main__":
    main()
