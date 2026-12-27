"""Package all scheduled 9.8E attempt evidence and the frozen source."""
import json
import subprocess
from pathlib import Path

from archive_native_intervention import ROOT, evidence_files
from archive_native_intervention_gate import checked_archive


STUDY = ROOT / "results/experiments/native_validation/native-matched-9.8e"


def archive_evidence():
    files = []
    for trial in sorted((STUDY / "runs").rglob("trial.json")):
        record = json.loads(trial.read_text(encoding="utf8"))
        run = Path(record["attempt"]["run"]) if record["attempt"]["run"] else None
        branch = trial.parent.relative_to(STUDY).as_posix()
        for name in ("trial.json", "controller.log", "scenario.json", "learning-options.json"):
            path = trial.parent / name
            if path.is_file():
                files.append((f"{branch}/trial/{name}", path))
        if run and run.is_dir():
            for path in sorted(evidence_files(run)):
                files.append((f"{branch}/run/{path.relative_to(run).as_posix()}", path))
            for name in ("healthy.db", "resume.db"):
                path = run / name
                if path.is_file():
                    files.append((f"{branch}/run/{name}", path))
    report = checked_archive(STUDY / "evidence-sanitized.zip", files, True)
    (STUDY / "evidence-manifest.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    return len(files), report["archive_sha256"]


def archive_source():
    tracked = subprocess.check_output(["git", "ls-files", "--cached", "--others",
                                       "--exclude-standard"], cwd=ROOT, text=True).splitlines()
    included = {p for p in tracked if p.endswith((".py", ".toml", ".tla", ".cfg"))
                or p in ("AGENTS.md", "pytest.ini")}
    special = ("protocol.json", "plan.json", "source-freeze.json")
    base = "results/experiments/native_validation/native-matched-9.8e/"
    included.update(base + p for p in special)
    included.add("docs/NATIVE_MATCHED_EVALUATION_PROTOCOL.md")
    files = [(p, ROOT / p) for p in sorted(included) if (ROOT / p).is_file()]
    report = checked_archive(STUDY / "source-snapshot-9.8e.zip", files, False)
    (STUDY / "source-manifest.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    return len(files), report["archive_sha256"]


if __name__ == "__main__":
    print("evidence", archive_evidence())
    print("source", archive_source())
