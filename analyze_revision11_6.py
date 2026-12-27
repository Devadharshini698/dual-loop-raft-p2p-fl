"""Read-only decision-opportunity analysis of frozen revision 11.5 ledgers."""
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import json
import platform
import subprocess
import sys


SOURCE = Path("results/revision11/11_5")
TARGET = Path("results/revision11/11_6")
POPULATIONS = ("development", "validation", "targeted")
GENERIC = "I_conventional_generic"
WITNESS = "J_conventional_witness"
MARGIN_MS = 40.0


def load(name):
    path = SOURCE / name / "raw_trials.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]
    return rows, sha256(path.read_bytes()).hexdigest()


def events(row):
    return row["workload"]["relay"]["events"]


def attempts(row):
    return {item["peer"]: item for item in events(row) if item["kind"] == "relay_attempt"}


def delivered(row):
    return {item["peer"] for item in events(row) if item["kind"] == "second_hop_delivered"}


def classify(delta):
    return "beneficial" if delta > MARGIN_MS else "harmful" if delta < -MARGIN_MS else "neutral"


def block(generic, witness):
    ga, wa = attempts(generic), attempts(witness)
    gd, wd = delivered(generic), delivered(witness)
    shared = sorted(ga.keys() & wa.keys())
    different = [p for p in shared if ga[p]["witness"] != wa[p]["witness"]]
    outcomes = Counter((p in gd, p in wd) for p in shared)
    gap = generic["recovery_ms"] - witness["recovery_ms"]
    return dict(seed=generic["seed"], case=generic["case"],
                generic_opportunities=generic["workload"]["relay"]["counts"].get("opportunities", 0),
                witness_opportunities=witness["workload"]["relay"]["counts"].get("opportunities", 0),
                generic_attempts=len(ga), witness_attempts=len(wa),
                generic_multi_candidates=sum(a["candidates"] > 1 for a in ga.values()),
                witness_multi_candidates=sum(a["candidates"] > 1 for a in wa.values()),
                matched_attempts=len(shared), different_choices=len(different),
                different_success=sum((p in gd) != (p in wd) for p in shared),
                both_delivered=outcomes[(True, True)], generic_only=outcomes[(True, False)],
                witness_only=outcomes[(False, True)], neither_delivered=outcomes[(False, False)],
                chosen_peer_pairs=[dict(peer=p, generic=ga[p]["witness"],
                                        witness=wa[p]["witness"], generic_delivered=p in gd,
                                        witness_delivered=p in wd) for p in different],
                checkpoint_benefit_ms=gap, classification=classify(gap),
                hindsight_two_arm_gain_over_generic_ms=max(0., gap),
                extra_total_bytes=witness["traffic"]["total_bytes"]-generic["traffic"]["total_bytes"],
                extra_witness_bytes=witness["traffic_detail"]["witness_bytes"]-
                    generic["traffic_detail"]["witness_bytes"])


def summarize(blocks):
    n = len(blocks)
    keys = ("generic_opportunities", "witness_opportunities", "generic_attempts",
            "witness_attempts", "generic_multi_candidates", "witness_multi_candidates",
            "matched_attempts", "different_choices", "different_success",
            "both_delivered", "generic_only", "witness_only", "neither_delivered")
    return dict(blocks=n, seed_blocks=len({b["seed"] for b in blocks}),
                totals={key:sum(b[key] for b in blocks) for key in keys},
                checkpoint_classes=dict(Counter(b["classification"] for b in blocks)),
                mean_checkpoint_benefit_ms=sum(b["checkpoint_benefit_ms"] for b in blocks)/n,
                mean_hindsight_two_arm_gain_ms=sum(
                    b["hindsight_two_arm_gain_over_generic_ms"] for b in blocks)/n,
                mean_extra_total_bytes=sum(b["extra_total_bytes"] for b in blocks)/n,
                mean_extra_witness_bytes=sum(b["extra_witness_bytes"] for b in blocks)/n,
                different_choice_blocks=sum(b["different_choices"] > 0 for b in blocks),
                different_choice_beneficial_blocks=sum(b["different_choices"] > 0 and
                    b["classification"] == "beneficial" for b in blocks),
                different_choice_harmful_blocks=sum(b["different_choices"] > 0 and
                    b["classification"] == "harmful" for b in blocks))


def population(name):
    rows, digest = load(name)
    by_key = {(r["seed"], r["case"], r["method"]): r for r in rows}
    blocks = sorted({(r["seed"], r["case"]) for r in rows})
    compared = [block(by_key[seed, case, GENERIC], by_key[seed, case, WITNESS])
                for seed, case in blocks]
    if any(by_key[s, c, GENERIC]["schedule_id"] !=
           by_key[s, c, WITNESS]["schedule_id"] for s, c in blocks):
        raise ValueError("unmatched fault schedules")
    return dict(input_sha256=digest, summary=summarize(compared), blocks=compared)


def main():
    TARGET.mkdir(parents=True, exist_ok=True)
    path = TARGET / "decision_opportunity.json"
    if path.exists():
        raise SystemExit(f"refusing to overwrite {path}")
    result = dict(source_commit=subprocess.check_output(["git", "rev-parse", "HEAD"],
                   text=True).strip(), created_at=datetime.now(timezone.utc).isoformat(),
                  python=sys.version, platform=platform.platform(),
                  method="paired existing decision events; no simulator rerun; 40 ms case margin",
                  caution="complete-treatment hindsight is not an achievable decision policy",
                  populations={name: population(name) for name in POPULATIONS})
    path.write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf8")
    print(path)
    for name, value in result["populations"].items():
        print(name, value["summary"])


if __name__ == "__main__":
    main()
