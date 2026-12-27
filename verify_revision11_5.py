"""Read-only consistency checks for revision 11.5 simulator evidence."""
from hashlib import sha256
from pathlib import Path
import json


ROOT = Path("results/revision11/11_5")


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def verify_checksums(root):
    expected = read(root / "checksums.json")
    return {name: sha256((root / name).read_bytes()).hexdigest() == value
            for name, value in expected.items()}


def verify_population(name):
    root = ROOT / name
    manifest = read(root / "manifest.json")
    rows = [json.loads(line) for line in (root / "raw_trials.jsonl").read_text(
        encoding="utf8").splitlines()]
    keys = {(r["seed"], r["case"], r["method"]) for r in rows}
    blocks = {(r["seed"], r["case"]) for r in rows}
    paired = all(len({r["schedule_id"] for r in rows if (r["seed"], r["case"]) == block}) == 1
                 and len({r["workload"]["reference_digest"] for r in rows
                          if (r["seed"], r["case"]) == block}) == 1 for block in blocks)
    return dict(rows=len(rows), unique=len(keys), expected=len(manifest["seeds"])*len(
        manifest["cases"])*len(manifest["treatments"]), blocks=len(blocks), paired=paired,
        statuses=sorted({r["status"] for r in rows}),
        prefix_conflicts=sum(not r["prefix_consistent"] for r in rows),
        model_mismatches=sum(not r["workload"]["exact_model"] for r in rows),
        duplicate_applications=sum(r["workload"]["duplicate_applications"] for r in rows),
        reserved_seed_used=any(61000 <= r["seed"] < 61050 or 58000 <= r["seed"] < 58050
                               for r in rows), checksums=verify_checksums(root))


def source_snapshot():
    items = read(ROOT / "source_snapshot.json")
    mismatches = [item["path"] for item in items if not Path(item["path"]).exists()
                  or sha256(Path(item["path"]).read_bytes()).hexdigest() != item["sha256"]]
    return dict(files=len(items), mismatches=mismatches)


def main():
    target = ROOT / "verification.json"
    if target.exists():
        raise SystemExit(f"refusing to overwrite {target}")
    result = {name: verify_population(name)
              for name in ("pilot", "development", "validation", "targeted")}
    result["historical_checksums"] = verify_checksums(ROOT / "historical")
    result["source_snapshot"] = source_snapshot()
    result["diagnostics_checksum"] = (sha256((ROOT / "diagnostics.json").read_bytes()).hexdigest()
        == read(ROOT / "diagnostics_checksum.json")["diagnostics.json"])
    target.write_text(json.dumps(result, indent=2), encoding="utf8")
    print(target)


if __name__ == "__main__":
    main()
