"""Read-only integrity and accounting check for the pinned native evidence export."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "results/revision11/11_8b/final"
MANIFEST = "bf0697b29bade559e894b62e14de3f1525a30180d4959dba177890edb47a63a4"


def check(actual, expected, label):
    if actual != expected:
        raise ValueError(f"{label}: expected {expected}, found {actual}")


def check_files(root):
    """Return the exact bytes checked, so callers never reopen unchecked paths."""
    manifest_path = root / "SHA256SUMS"
    if manifest_path.is_symlink():
        raise ValueError("Unexpected manifest link")
    manifest = manifest_path.read_bytes()
    check(hashlib.sha256(manifest).hexdigest(), MANIFEST, "Pinned SHA256SUMS")
    entries = manifest.decode("utf-8").splitlines()
    check(len(entries), 47, "Manifest entries")
    verified = {}
    for line in entries:
        expected, name = line.split("  ", 1)
        path = root / name
        if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError(f"Unexpected file location: {name}")
        if name in verified or not path.is_file():
            raise ValueError(f"Duplicate or missing manifest file: {name}")
        payload = path.read_bytes()
        check(hashlib.sha256(payload).hexdigest(), expected, name)
        verified[name] = payload
        # The original verifier prefers a loose JSON file if both formats exist.
        if name.endswith(".json.gz") and (path.with_suffix("").exists() or path.with_suffix("").is_symlink()):
            raise ValueError(f"Extra unlisted JSON beside {name}. Use a clean checkout.")
    print("47/47 published file hashes match the pinned manifest.")
    return verified


def total(rows, field):
    return sum(row[field] or 0 for row in rows)


def check_runs(rows):
    check(len(rows), 70, "Configurations")
    for field in ("id", "attempt", "run"):
        check(len({row[field] for row in rows}), 70, field)
    expected = {"R": (25, 24, 121, 125, 480), "M": (17, 9, 110, 170, 500),
                "X": (28, 27, 136, 140, 680)}
    for cohort, target in expected.items():
        group = [row for row in rows if row["id"].startswith(cohort + "/")]
        counts = tuple(total(group, k) for k in ("full", "completed", "target", "acknowledged"))
        check((len(group), *counts), target, cohort)
    for row in rows:
        check(row["members"], 5 * row["completed"], row["id"])
        if row["compared_rounds"]:
            check(row["max_abs_error"], 0, row["id"] + " recorded model error")
    fields = ("completed", "physical_manifests", "members", "acknowledged", "pending",
              "compared_rounds", "duplicate_logical_observed", "unauthorized_observed")
    check(tuple(total(rows, key) for key in fields), (367, 369, 1835, 1660, 49, 332, 0, 0),
          "Published totals")
    for mode, rounds, size in (("N1", 29, 238519), ("N2", 71, 540626)):
        arm = [r for r in rows if r["id"].startswith("M/") and r["mode"] == mode]
        check((len(arm), total(arm, "completed"), total(arm, "target"), total(arm, "frame_bytes")),
              (8, rounds, 80, size), mode)
    print("70 configurations, 60 full runs, 367 checkpoints, 332 reported matches.")
    print("N1 29/80 and N2 71/80. No training, network access or model reconstruction.")


if __name__ == "__main__":
    try:
        verified = check_files(ROOT)
        check_runs(json.loads(verified["FINAL_RESULTS.json"])["trials"])
    except (OSError, KeyError, TypeError, ValueError) as error:
        raise SystemExit(f"Publication check failed: {error}") from error
