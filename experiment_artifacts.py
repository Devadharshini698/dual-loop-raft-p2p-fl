"""Append-only experiment artifacts. Keep the original data formats for readers."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

import numpy as np


ROOT = Path(__file__).resolve().parent


def run_directory(name, root=ROOT / "results" / "experiments"):
    path = Path(root) / name / uuid4().hex
    path.mkdir(parents=True, exist_ok=False)
    return path


def revision():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                       stderr=subprocess.DEVNULL, text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def provenance(experiment, seed, configuration, source, method):
    files = [*ROOT.glob("*.py")]
    for folder in ("src", "physical_testbed", "flowerapp"):
        files.extend((ROOT / folder).rglob("*.py"))
    files.extend((ROOT / "src").rglob("*.json"))
    files.extend((ROOT / "flowerapp").rglob("*.toml"))
    hashes = {p.relative_to(ROOT).as_posix(): sha256(p.read_bytes()).hexdigest()
              for p in sorted(files)}
    return dict(experiment_type=experiment, seed=seed, configuration=configuration,
                git_commit=revision(), source_sha256=hashes, data_source=source,
                measurement_method=method, python=sys.version.split()[0], numpy=np.__version__)


def sidecar(path, metadata):
    path = Path(path)
    info = dict(metadata, artifact=path.name, sha256=sha256(path.read_bytes()).hexdigest())
    with path.with_name(path.name + ".provenance.json").open("x", encoding="utf8") as out:
        json.dump(info, out, indent=2, allow_nan=False)


def study_metadata(name, rows, source="Seeded simulated protocol and workload observations"):
    records = rows if isinstance(rows, list) else [rows]
    seeds = sorted({r["seed"] for r in records if isinstance(r, dict) and "seed" in r})
    if isinstance(rows, dict):
        seeds = rows.get("seeds", seeds)
    if not seeds and isinstance(rows, dict) and all(k.isdecimal() for k in rows):
        seeds = [int(k) for k in rows]
    settings = {key: sorted({str(r[key]) for r in records if isinstance(r, dict) and key in r})
                for key in ("case", "scenario", "mode", "policy", "version", "variant",
                            "incremental", "enabled", "period", "clients", "stage")}
    script = Path(sys.argv[0]).name
    if script == "run_matched_study.py":
        settings.update(training_seeds=list(range(24)), bootstrap_seed=42, resamples=2000,
                        training_vectors_per_trace=[1, 2], exchange_period=20, peers=5)
    if script in ("run_calibration_study.py", "run_confidence_alarm_holdout.py"):
        settings["calibration_seeds"] = list(range(101000,101060))
    if script == "run_native_receipt_overhead.py":
        settings.update(repetitions=3, input="constant arrays of ones")
    if not seeds:
        seeds = None
    return provenance(name, seeds, dict(runner=script, arguments=sys.argv[1:], **settings),
                      source, f"{script} produced {name}. See runner and raw rows for definitions.")


def latest(directory, filename):
    files = list(Path(directory).glob("*/" + filename))
    return max(files, key=lambda p: p.stat().st_mtime_ns, default=None)
