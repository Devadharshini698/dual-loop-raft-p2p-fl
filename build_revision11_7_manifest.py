"""Hash the frozen 11.7 source, reports and complete simulator evidence."""
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import argparse
import json
import platform
import subprocess
import sys


ROOT = Path("results/revision11/11_7")
PHASES = ("pilot", "pilot_instrumented", "representative", "stability", "targeted")
SOURCE = (".gitignore", "run_revision11_7.py", "analyze_revision11_7.py",
          "analyze_revision11_7_cases.py", "analyze_revision11_7_fault_windows.py",
          "build_revision11_7_manifest.py", "verify_revision11_7_evidence.py",
          "src/baselines/benchmark.py",
          "src/baselines/benchmark_wire.py", "src/baselines/benchmark_workload.py",
          "src/baselines/multiround_trial.py", "src/baselines/multiround_workload.py",
          "src/baselines/multiround_scenarios.py",
          "tests/integration/test_revision11_7_multiround.py")


def metadata(path):
    raw = path.read_bytes()
    return dict(sha256=sha256(raw).hexdigest(),
                canonical_lf_sha256=sha256(raw.replace(b"\r\n", b"\n")).hexdigest(),
                bytes=len(raw), records=len(raw.splitlines()) if path.suffix == ".jsonl" else None)


def paths(target_name):
    result = [Path(name) for name in SOURCE]
    result.extend(sorted(Path("docs").glob("REVISION_11_7_*.md")))
    for phase in PHASES:
        directory = ROOT / phase
        result.extend(sorted(p for p in directory.iterdir() if p.is_file()))
    result.extend(sorted((ROOT / "representative/source_at_run").iterdir()))
    result.extend(sorted(p for p in ROOT.iterdir() if p.is_file()
                         and p.name != target_name))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", default="evidence_manifest.json")
    target = ROOT / parser.parse_args().name
    if target.exists():
        raise SystemExit(f"refusing to overwrite {target}")
    files = {p.as_posix(): metadata(p) for p in paths(target.name)}
    representative = json.loads((ROOT / "representative/analysis_final.json").read_text(encoding="utf8"))
    stability = json.loads((ROOT / "stability/analysis_final.json").read_text(encoding="utf8"))
    targeted = json.loads((ROOT / "targeted/analysis_final.json").read_text(encoding="utf8"))
    verdict = {name:dict(sessions=data["sessions"], integrity_errors=len(data["integrity_errors"]),
                         matched_block_errors=len(data["matched_block_errors"]))
               for name,data in (("representative",representative),
                                 ("stability",stability),("targeted",targeted))}
    result = dict(created_at=datetime.now(timezone.utc).isoformat(),
                  source_parent=subprocess.check_output(["git", "rev-parse", "HEAD"],text=True).strip(),
                  python=sys.version, platform=platform.platform(),
                  note="raw hashes describe this working tree; LF hashes support text checkout comparison",
                  trial_validation=verdict, files=files)
    target.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf8")
    print(target, len(files), "files", verdict)


if __name__ == "__main__":
    main()
