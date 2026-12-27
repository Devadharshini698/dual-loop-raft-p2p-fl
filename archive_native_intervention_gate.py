"""Archive 9.8D.1 native evidence and an exact, independently testable source snapshot."""
import json
import subprocess
import zipfile
from pathlib import Path

from archive_native_intervention import ROOT, add_file, digest, evidence_files, sanitized


STUDY = ROOT / "results/experiments/native_validation/intervention-9.8d1"


def checked_archive(output, files, clean_text):
    entries = []
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, path in files:
            raw = path.read_bytes()
            if clean_text and path.suffix == ".db":
                private = (str(Path.home()).encode().lower(),
                           str(Path.home()).replace("\\", "/").encode().lower(),
                           b"sdevadharshini698" + b"@gmail.com",
                           b"-----begin" + b" private key-----",
                           b"github" + b"_pat_", b"gh" + b"p_")
                if any(marker in raw.lower() for marker in private):
                    raise ValueError(f"sensitive database contents: {name}")
                value = raw
            else:
                value = sanitized(raw) if clean_text else raw
            if not clean_text and sanitized(raw) != raw:
                raise ValueError(f"source contains a personal path or author email: {name}")
            add_file(archive, name, value)
            entries.append(dict(path=name, raw_sha256=digest(raw),
                                archived_sha256=digest(value), bytes=len(value)))
        add_file(archive, "archive-manifest.json", json.dumps(entries, indent=2).encode("utf8"))
    with zipfile.ZipFile(output) as archive:
        if archive.testzip() is not None:
            raise ValueError("archive failed CRC check")
        for row in entries:
            if digest(archive.read(row["path"])) != row["archived_sha256"]:
                raise ValueError("archive member hash mismatch")
    return dict(archive_sha256=digest(output.read_bytes()), entries=entries)


def evidence_archive():
    files = []
    for trial in sorted((STUDY / "runs").rglob("trial.json")):
        attempt = json.loads(trial.read_text(encoding="utf8"))["attempt"]
        run = None if not attempt["run"] else Path(attempt["run"])
        branch = trial.parent.relative_to(STUDY).as_posix()
        for path in (trial, trial.parent / "controller.log", trial.parent / "scenario.json",
                     trial.parent / "learning-options.json"):
            if path.is_file():
                files.append((f"{branch}/trial/{path.name}", path))
        if run and run.is_dir():
            for path in sorted(evidence_files(run)):
                files.append((f"{branch}/run/{path.relative_to(run).as_posix()}", path))
            for filename in ("healthy.db", "resume.db"):
                path = run / filename
                if path.is_file():
                    files.append((f"{branch}/run/{filename}", path))
    report = checked_archive(STUDY / "evidence-sanitized.zip", files, True)
    (STUDY / "evidence-manifest.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    return len(files), report["archive_sha256"]


def source_archive():
    tracked = subprocess.check_output(["git", "ls-files", "--cached", "--others",
                                       "--exclude-standard"], cwd=ROOT, text=True).splitlines()
    allowed = (".py", ".toml", ".tla", ".cfg")
    paths = sorted({p for p in tracked if p.endswith(allowed) or p in (
        "AGENTS.md", "pytest.ini",
        "results/experiments/native_validation/matched-policy-9.8c/protocol.json")})
    files = [(name, ROOT / name) for name in paths if (ROOT / name).is_file()]
    report = checked_archive(STUDY / "source-snapshot-9.8d1.zip", files, False)
    (STUDY / "source-manifest.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    return len(files), report["archive_sha256"]


if __name__ == "__main__":
    print("evidence", evidence_archive())
    print("source", source_archive())
