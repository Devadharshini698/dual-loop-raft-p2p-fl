"""Hash saved development artifacts and current reconstruction sources."""
import argparse
from hashlib import sha256
import json
from pathlib import Path


SOURCES = (
    "run_revision11_2.py", "src/ml/self_labeler_v2.py", "src/ml/logistic.py",
    "src/ml/features.py", "src/ml/fast_loop.py", "src/fault_stream.py",
    "src/gap_diagnostics.py", "src/calibration_training.py",
    "src/baselines/benchmark_config.py", "src/baselines/benchmark_detector.py",
    "src/baselines/benchmark_training.py", "src/baselines/benchmark_metrics.py",
)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    root = Path(__file__).resolve().parent.parent
    artifacts = {item.name: digest(item) for item in folder.iterdir()
                 if item.is_file() and item.name != "artifact_manifest.json"}
    sources = {name: digest(root / name) for name in SOURCES}
    manifest = dict(artifact_sha256=artifacts, current_reconstruction_source_sha256=sources,
                    source_note="Raw trial algorithms were not changed after execution; the runner's summary and provenance code were repaired later. Base Git commit is dirty and does not alone identify exact source.",
                    trial_ledger_rows=sum(1 for _ in (folder / "trials.jsonl").open(encoding="utf8")))
    with (folder / "artifact_manifest.json").open("x", encoding="utf8", newline="\n") as output:
        json.dump(manifest, output, sort_keys=True, indent=2)


if __name__ == "__main__":
    main()
