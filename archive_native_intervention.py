"""Package selected 9.8D logs and exact source without local paths or secrets."""
import hashlib
import json
import re
import subprocess
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent
STUDY = ROOT / "results/experiments/native_validation/intervention-9.8d"
SENSITIVE = ("sdevadharshini698" + "@gmail.com", "-----BEGIN" + " PRIVATE KEY-----",
             "github" + "_pat_", "gh" + "p_")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def add_file(archive, name, data):
    info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    archive.writestr(info, data)


def sanitized(data):
    value = data.decode("utf8", "replace")
    for path, token in ((str(ROOT), "<PROJECT_ROOT>"), (str(Path.home()), "<USER_HOME>")):
        for form in (path, path.replace("\\", "\\\\"), path.replace("\\", "/")):
            value = re.sub(re.escape(form), lambda _: token, value, flags=re.IGNORECASE)
    value = value.replace("sdevadharshini698" + "@gmail.com", "<AUTHOR_EMAIL>")
    home = str(Path.home())
    for marker in SENSITIVE + (home, home.replace("\\", "\\\\")):
        if marker.lower() in value.lower():
            raise ValueError(f"sensitive marker remains: {marker}")
    return value.encode("utf8")


def evidence_files(run):
    yield from (p for p in run.iterdir() if p.is_file() and p.suffix in (".json", ".log"))
    for folder in (run / "state", run / "runs/demo"):
        if folder.is_dir():
            yield from (p for p in folder.rglob("*") if p.is_file() and p.suffix in (".json", ".jsonl"))


def evidence_archive():
    output = STUDY / "pilot-evidence-sanitized.zip"
    entries = []
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for trial in sorted((STUDY / "runs").rglob("trial.json")):
            attempt = json.loads(trial.read_text(encoding="utf8"))["attempt"]
            run = Path(attempt["run"]) if attempt["run"] else None
            files = [trial, trial.parent / "controller.log"]
            if run and run.is_dir():
                files.extend(evidence_files(run))
            for path in files:
                if not path.is_file():
                    continue
                branch = trial.parent.relative_to(STUDY).as_posix()
                suffix = "trial/" + path.name if path in (trial, trial.parent / "controller.log") else (
                    "run/" + path.relative_to(run).as_posix())
                name = branch + "/" + suffix
                raw = path.read_bytes()
                clean = sanitized(raw)
                add_file(archive, name, clean)
                entries.append(dict(path=name, raw_sha256=digest(raw),
                                    archived_sha256=digest(clean), bytes=len(clean)))
        add_file(archive, "archive-manifest.json", json.dumps(entries, indent=2).encode("utf8"))
    with zipfile.ZipFile(output) as archive:
        if archive.testzip() is not None:
            raise ValueError("evidence archive failed CRC check")
        for row in entries:
            if digest(archive.read(row["path"])) != row["archived_sha256"]:
                raise ValueError("evidence archive hash mismatch")
    manifest = STUDY / "pilot-evidence-manifest.json"
    manifest.write_text(json.dumps(dict(archive_sha256=digest(output.read_bytes()),
                                        entries=entries), indent=2), encoding="utf8")
    return output, len(entries)


def source_archive():
    tracked = subprocess.check_output(["git", "ls-files"], cwd=ROOT, text=True).splitlines()
    new = ("run_matched_policy_pilot.py", "summarize_matched_policy.py",
           "run_native_intervention_pilot.py", "run_native_udp_intervention_pilot.py",
           "summarize_native_intervention.py", "archive_native_intervention.py",
           "tests/unit/test_matched_policy_pilot.py", "tests/unit/test_native_application_seed.py",
           "tests/unit/test_native_policy_isolation.py", "tests/unit/test_native_intervention_pilot.py",
           "results/experiments/native_validation/matched-policy-9.8c/protocol.json")
    paths = sorted({name for name in (*tracked, *new) if name.endswith((".py", ".toml", ".tla", ".cfg"))
                    or name in ("AGENTS.md", "pytest.ini",
                                "results/experiments/native_validation/matched-policy-9.8c/protocol.json")})
    output = STUDY / "source-snapshot-9.8d.zip"
    entries = []
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in paths:
            path = ROOT / name
            if not path.is_file():
                continue
            data = path.read_bytes()
            sanitized(data)
            add_file(archive, name, data)
            entries.append(dict(path=name, sha256=digest(data)))
        add_file(archive, "source-manifest.json", json.dumps(entries, indent=2).encode("utf8"))
    with zipfile.ZipFile(output) as archive:
        if archive.testzip() is not None:
            raise ValueError("source archive failed CRC check")
        for row in entries:
            if digest(archive.read(row["path"])) != row["sha256"]:
                raise ValueError("source archive hash mismatch")
    manifest = STUDY / "source-manifest-9.8d.json"
    manifest.write_text(json.dumps(dict(archive_sha256=digest(output.read_bytes()),
                                        entries=entries), indent=2), encoding="utf8")
    return output, len(entries)


if __name__ == "__main__":
    print("evidence", evidence_archive())
    print("source", source_archive())
