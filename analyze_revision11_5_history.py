"""Classify historical paired outcomes without pooling incompatible cohorts."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json

from run_revision11_5 import action_count


SOURCES = {
    "11_3": Path("results/revision11/11_3/matched_verified/raw_trials.jsonl"),
    "11_4": Path("results/revision11/11_4/matched_verified/raw_trials.jsonl"),
}
PAIRS = {
    "11_3": (("B_timeout", "A_direct", "installed"),
             ("C_witness_relay", "A_direct", "relay"),
             ("C_witness_relay", "E_generic_relay", "relay"),
             ("D_relay_timeout", "C_witness_relay", "installed")),
    "11_4": (("B_timeout", "A_direct", "installed"),
             ("C_witness_relay", "A_direct", "relay"),
             ("F_pre_vote", "A_direct", "prevote"),
             ("G_check_quorum", "A_direct", "quorum"),
             ("H_conventional", "A_direct", "prevote"),
             ("I_conventional_generic", "H_conventional", "relay"),
             ("J_conventional_witness", "I_conventional_generic", "relay"),
             ("C_witness_relay", "M_evidence_matched", "relay"),
             ("D_relay_timeout", "I_conventional_generic", "installed")),
}
MARGIN = 40.0


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]


def count_action(row, kind):
    return row.get("check_quorum_stepdowns", 0) if kind == "quorum" else action_count(row, kind)


def classify(own, specs):
    lookup = {(r["seed"], r["case"], r["method"]): r for r in own}
    result, selected = {}, {}
    keys = sorted({(r["seed"], r["case"]) for r in own})
    for candidate, control, kind in specs:
        records = []
        for seed, case in keys:
            a, b = lookup[seed, case, candidate], lookup[seed, case, control]
            delta = b["recovery_ms"] - a["recovery_ms"]
            actions = count_action(a, kind)
            traffic = a["traffic"]["total_bytes"] - b["traffic"]["total_bytes"]
            label = ("not_activated" if not actions else "beneficial" if delta > MARGIN
                     else "harmful" if delta < -MARGIN else "neutral")
            records.append(dict(seed=seed, case=case, delta_ms=delta, extra_bytes=traffic,
                                actions=actions, classification=label))
        name = f"{candidate} vs {control}"
        counts = Counter(r["classification"] for r in records)
        result[name] = dict(counts=dict(counts),
            extra_traffic_neutral=sum(r["classification"] == "neutral" and r["extra_bytes"] > 0
                                      for r in records), observations=records)
        selected[name] = sorted(records, key=lambda r: r["delta_ms"])[:2]
    return result, selected


def timeline(row):
    events = [dict(at=e["at"], kind="work:"+e["kind"], detail=e)
              for e in row["workload"]["events"] if "at" in e]
    events += [dict(at=e["at"], kind="relay:"+e["kind"], detail=e)
               for e in row["workload"]["relay"]["events"] if "at" in e]
    events += [dict(at=e["at"], kind="vote", detail=e) for e in row["votes"]]
    events += [dict(at=e["at"], kind="leader", detail=e) for e in row["leaders"]]
    for node, traces in row.get("protocol_events", {}).items():
        events += [dict(at=e[0], kind="protocol:"+e[1], node=node, detail=e)
                   for e in traces if e[1] != "pre_vote_reply"]
    return sorted(events, key=lambda e: (e["at"], e["kind"]))


def references(own, selected):
    lookup = {(r["seed"], r["case"], r["method"]): r for r in own}
    result = {}
    for name, observations in selected.items():
        candidate, control = name.split(" vs ")
        result[name] = []
        for ref in observations:
            seed, case = ref["seed"], ref["case"]
            result[name].append(dict(reference=ref,
                candidate=dict(timeline=timeline(lookup[seed, case, candidate]),
                               faults=lookup[seed, case, candidate]["faults"],
                               relay=lookup[seed, case, candidate]["workload"]["relay"]),
                control=dict(timeline=timeline(lookup[seed, case, control]),
                             faults=lookup[seed, case, control]["faults"])))
    return result


def main():
    root = Path("results/revision11/11_5/historical")
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise SystemExit(f"refusing to overwrite {root}")
    for cohort, source in SOURCES.items():
        own = rows(source)
        classified, selected = classify(own, PAIRS[cohort])
        (root / f"{cohort}_classifications.json").write_text(
            json.dumps(classified, indent=2), encoding="utf8")
        (root / f"{cohort}_case_traces.json").write_text(
            json.dumps(references(own, selected), indent=2), encoding="utf8")
    manifest = dict(sources={k: dict(path=str(v), sha256=sha256(v.read_bytes()).hexdigest())
                             for k, v in SOURCES.items()}, tolerance_ms=MARGIN,
                    rule="classify only blocks with observed candidate action; do not pool cohorts")
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    (root / "checksums.json").write_text(json.dumps({p.name: sha256(p.read_bytes()).hexdigest()
        for p in root.iterdir() if p.is_file()}, indent=2), encoding="utf8")
    print(root)


if __name__ == "__main__":
    main()
