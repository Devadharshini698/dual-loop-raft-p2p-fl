"""Read the three published datasets needed for the overview. No execution path."""

import csv
import gzip
import io
import json
import re
from collections import Counter
from hashlib import sha256
from pathlib import Path

from fastapi import HTTPException

COMMIT = "c145dc28340fb423028d78210137e98c27458565"
PIN = "bf0697b29bade559e894b62e14de3f1525a30180d4959dba177890edb47a63a4"
EXPORT = Path("results/revision11/11_8b/final")
SOURCES = ("FINAL_RESULTS.json", "data/rounds.csv", "data/frames.csv")
COHORTS = {"recovery": "Process recovery", "forwarding": "Repeated delivery", "extended": "Targeted failures"}
SCHEDULES = ("Healthy", "Single refusal", "Alternating refusals", "Consecutive refusals",
             "Rotating client", "Two simultaneous clients", "Both routes unavailable", "Restoration")


def _read(root, name, expected, binary=False):
    try:
        data = (root / name).read_bytes()
    except OSError as exc:
        raise HTTPException(503, f"Missing or unreadable file: {name}") from exc
    if sha256(data).hexdigest() != expected:
        raise HTTPException(409, f"Revision 11.8B checksum mismatch: {name}")
    return data if binary else data.decode("utf-8-sig")


def _paired(trials):
    groups = {item["key"]: item for item in trials if item["cohort"] == "forwarding" and item["mode"] != "N0"}
    schedules = []
    for index, label in enumerate(SCHEDULES, 1):
        direct, relay = (groups[f"MR{index}-{mode}"] for mode in ("N1", "N2"))
        if direct["target"] != relay["target"] or direct["seed"] != relay["seed"]:
            raise ValueError("Unmatched schedules")
        schedules.append(dict(name=label, target=direct["target"], direct=direct["completed"],
                              relay=relay["completed"], seed=direct["seed"], key=f"MR{index}"))
    if len(groups) != 2 * len(schedules) or len({s["seed"] for s in schedules}) != 1:
        raise ValueError("Unexpected schedule set")
    return schedules


def _inventory(trials):
    totals = {}
    for field in ("completed", "physical_manifests", "members", "acknowledged", "pending",
                  "unauthorized_observed", "duplicate_logical_observed"):
        totals[field] = sum(t[field] for t in trials if t[field] is not None)
    cohorts = []
    for code, title in COHORTS.items():
        group = [t for t in trials if t["cohort"] == code]
        cohorts.append(dict(name=title, runs=len(group), full=sum(t["full"] for t in group),
                            checkpoints=sum(t["completed"] for t in group), target=sum(t["target"] for t in group)))
    totals.update(runs=len(trials), full=sum(t["full"] for t in trials))
    return totals, cohorts


def _check_records(trials, sources):
    rows = list(csv.DictReader(io.StringIO(sources["data/rounds.csv"])))
    positions = Counter(r["id"] for r in rows)
    compared = [r for r in rows if r["max_abs_error"] != ""]
    counts = Counter(r["id"] for r in compared)
    frames = Counter()
    for frame in csv.DictReader(io.StringIO(sources["data/frames.csv"])):
        frames[frame["id"]] += int(frame["size"])
    if len({t["id"] for t in trials}) != len(trials):
        raise ValueError("Duplicate trial")
    for t in trials:
        if positions[t["id"]] != t["completed"] or counts[t["id"]] != t["compared_rounds"]:
            raise ValueError("Round count mismatch")
        if t["cohort"] == "forwarding" and t["mode"] != "N0" and frames[t["id"]] != t["frame_bytes"]:
            raise ValueError("Delivery cost mismatch")
    return dict(compared=len(compared), exact=sum(float(r["max_abs_error"]) == 0 for r in compared))


def load_overview(project):
    root = project / EXPORT
    manifest = _read(root, "SHA256SUMS", PIN)
    try:
        hashes = {path: digest for digest, path in (line.split("  ", 1) for line in manifest.splitlines())}
        sources = {path: _read(root, path, hashes[path]) for path in SOURCES}
        trials = json.loads(sources["FINAL_RESULTS.json"])["trials"]
        totals, cohorts = _inventory(trials)
        totals.update(_check_records(trials, sources))
        costs = {mode: sum(t["frame_bytes"] for t in trials if t["cohort"] == "forwarding" and t["mode"] == mode)
                 for mode in ("N1", "N2")}
        interrupted = [t for t in trials if t["cohort"] == "recovery" and
                       re.fullmatch(r"\d+-(C3|C9|C10)-N2", t["key"])]
        totals.update(interrupted=len(interrupted), recovered=sum(
            t["full"] and t["assessed"] == "verified" and t["max_abs_error"] == 0
            and t["compared_rounds"] == t["target"] for t in interrupted))
        return dict(totals=totals, cohorts=cohorts, schedules=_paired(trials), costs=costs,
                    commit=COMMIT, path=EXPORT.as_posix(), sources=list(sources), manifest=PIN)
    except (KeyError, TypeError, ValueError, csv.Error) as exc:
        raise HTTPException(409, "Inconsistent trial ledger, round data or frame data") from exc


def identity_example(project):
    """A separate, verifiable historical identity. Walkthrough status never comes from it."""
    root = project / EXPORT
    manifest = _read(root, "SHA256SUMS", PIN)
    hashes = {path: digest for digest, path in (line.split("  ", 1) for line in manifest.splitlines())}
    name = "data/prefix.json.gz"
    logs = json.loads(gzip.decompress(_read(root, name, hashes[name], binary=True)))
    trial = "M/MR2-N2"
    entry = next(e for _, e in logs[trial] if e["round"] == 3)
    prior = next(c for c in entry["contributions"] if c["client"] == "node1")
    return {**prior, "run": trial, "base": entry["base"], "session": entry["session"], "round": entry["round"]}
