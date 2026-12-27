"""Read-only diagnostics for representative and targeted simulator ledgers."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from statistics import mean
import json


ROOT = Path("results/revision11/11_5")
POPULATIONS = ("development", "validation", "targeted")


def rows(population):
    path = ROOT / population / "raw_trials.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]


def acceptance_delays(row):
    events = row["workload"]["events"]
    fits = {e["peer"]: e["at"] for e in events if e["kind"] == "fit"}
    accepted = {}
    for event in events:
        if event["kind"] == "receipt" and event["status"] == "pending":
            accepted.setdefault(event["client"], event["at"])
    return [at-fits[peer] for peer, at in accepted.items() if peer in fits]


def traffic(row):
    kinds = row["bytes_by_kind"]
    return dict(consensus=sum(v for k, v in kinds.items() if k in (
        "HEARTBEAT", "HEARTBEAT_ACK", "VOTE_REQ", "VOTE_RESP")),
        prevote=kinds.get("PRE_VOTE_REQ", 0)+kinds.get("PRE_VOTE_RESP", 0),
        witness=kinds.get("WITNESS_REQ", 0)+kinds.get("WITNESS_RESP", 0),
        direct=kinds.get("client", 0),
        relay=kinds.get("relay_first", 0)+kinds.get("relay_second", 0),
        ack=kinds.get("receipt_ack", 0)+kinds.get("relay_ack_first", 0)+
            kinds.get("relay_ack_second", 0),
        retransmission_candidate=row["traffic_detail"]["repeated_entry_candidate_bytes"])


def population_report(own):
    result = {}
    for method in sorted({r["method"] for r in own}):
        subset = [r for r in own if r["method"] == method]
        delays = [v for r in subset for v in acceptance_delays(r)]
        categories = [traffic(r) for r in subset]
        accepted = sum(r["workload"]["relay"]["counts"].get("accepted_relayed", 0)
                       for r in subset)
        result[method] = dict(mean_readiness_to_acceptance_ms=mean(delays) if delays else None,
            communication={k: mean(c[k] for c in categories) for k in categories[0]},
            relay_attempts=sum(r["workload"]["relay"]["attempts"] for r in subset),
            accepted_relayed=accepted,
            relay_bytes_per_accepted=(sum(c["relay"] for c in categories)/accepted
                                      if accepted else None),
            cancelled_checkpoints=sum(r["workload"]["cancelled_checkpoints"] for r in subset))
    return result


def scenario_pairs(own):
    lookup = {(r["seed"], r["case"], r["method"]): r for r in own}
    result = {}
    for case in sorted({r["case"] for r in own}):
        seeds = sorted({r["seed"] for r in own if r["case"] == case})
        def improvement(a, b):
            return mean(lookup[s, case, b]["recovery_ms"]-
                        lookup[s, case, a]["recovery_ms"] for s in seeds)
        result[case] = dict(I_vs_H_ms=improvement("I_conventional_generic", "H_conventional"),
                            J_vs_I_ms=improvement("J_conventional_witness", "I_conventional_generic"),
                            D_vs_I_ms=improvement("D_relay_timeout", "I_conventional_generic"))
    return result


def selected_trace(own, candidate, control, case, seed):
    lookup = {(r["seed"], r["case"], r["method"]): r for r in own}
    result = {}
    for method in (candidate, control):
        row = lookup[seed, case, method]
        result[method] = dict(recovery_ms=row["recovery_ms"], traffic=row["traffic"],
            faults=row["faults"], votes=row["votes"], leaders=row["leaders"],
            pre_vote_attempts=row["pre_vote_attempts"],
            check_quorum_stepdowns=row["check_quorum_stepdowns"],
            workload_events=row["workload"]["events"],
            relay_events=row["workload"]["relay"]["events"],
            protocol_events=row["protocol_events"], funnel=row["funnel"])
    return result


def main():
    output = ROOT / "diagnostics.json"
    if output.exists():
        raise SystemExit(f"refusing to overwrite {output}")
    result = {}
    for name in POPULATIONS:
        own = rows(name)
        result[name] = dict(methods=population_report(own), scenarios=scenario_pairs(own),
                            status=dict(Counter(r["status"] for r in own)))
    targeted = rows("targeted")
    result["selected_traces"] = dict(
        witness_failure=selected_trace(targeted, "I_conventional_generic",
            "J_conventional_witness", "witness_failure", 59003),
        no_witness=selected_trace(targeted, "I_conventional_generic",
            "J_conventional_witness", "no_witness", 59000),
        already_delivered=selected_trace(targeted, "I_conventional_generic",
            "J_conventional_witness", "already_delivered_at_fault", 59000))
    output.write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf8")
    (ROOT / "diagnostics_checksum.json").write_text(json.dumps(
        {output.name: sha256(output.read_bytes()).hexdigest()}, indent=2), encoding="utf8")
    print(output)


if __name__ == "__main__":
    main()
