"""Recheck manuscript numbers against frozen records without running experiments."""
import csv
import json
import re
from pathlib import Path
from statistics import median

root = Path(__file__).resolve().parents[1]
rows = list(csv.DictReader((root / "results/final10/trials.csv").open(newline="", encoding="utf-8")))
primary = json.loads((root / "results/final10/analysis.json").read_text())["primary"]
classes = json.loads((root / "results/final10/classifier-summary.json").read_text())
native = list(csv.DictReader((root / "results/experiments/native_validation/native-matched-9.8e/audited-trials.csv").open(newline="", encoding="utf-8")))
formal = json.loads((root / "results/formal9_10/python-bounded.json").read_text())
summary = json.loads((root / "results/experiments/baseline_benchmark/9d5f2943628044e99720cc5f77f14fd6/summary.json").read_text())["methods"]
learning = json.loads((root / "results/experiments/baseline_benchmark/9d5f2943628044e99720cc5f77f14fd6/learning.json").read_text())
paper = (root / "manuscript/main.md").read_text(encoding="utf-8")
bib = (root / "manuscript/references.bib").read_text(encoding="utf-8")
verification = json.loads((root / "manuscript/literature-verification.json").read_text(encoding="utf-8"))["records"]
checks = {
    "600 completed": len(rows) == 600 and all(r["status"] == "complete" for r in rows),
    "integrity": all(r["prefix_consistent"] == "True" and r["exact_model"] == "True" and int(r["duplicate_applications"]) == 0 for r in rows),
    "four avoided handovers": sum(int(r["handovers"]) for r in rows if r["case"] in {"delay", "asymmetric"} and r["arm"] == "standard") == 4 and sum(int(r["handovers"]) for r in rows if r["case"] in {"delay", "asymmetric"} and r["arm"] == "witness") == 0,
    "paired difference and interval": round(primary["mean_delta"], 3) == -.133 and [round(x, 3) for x in primary["ci95_mean_delta"]] == [-.267, -.033],
    "crash successor": all(round(median(float(r["leader_successor_ms"]) for r in rows if r["case"] == "crash" and r["arm"] == arm), 1) == 196.7 for arm in ("standard", "witness", "local", "dual")),
    "crash workload completion": round(median(float(r["workload_completion_ms"]) for r in rows if r["case"] == "crash" and r["arm"] == "standard"), 1) == 521.4,
    "classifier cohort": all(sum(x["support"]) == 439 for x in classes),
    "classifier macro F1": round(next(x["macro_f1"] for x in classes if x["arm"] == "local"), 3) == .439 and round(next(x["macro_f1"] for x in classes if x["arm"] == "dual"), 3) == .370,
    "native original/posthoc": len(native) == 40 and sum(r["status"] == "verified" for r in native) == 35 and sum(r["status"] == "failed" for r in native) == 5 and sum(r["original_status"] == "verified" for r in native) == 17,
    "formal bounds": formal["result"]["passed"] and formal["result"]["states_checked"] == 103000 and formal["result"]["depth"] == 7,
    "simulator fallback distinction": summary["local"]["decisions"]["fallback"] == {"below_action_threshold": 48, "ambiguous_silence": 240, "high_entropy": 17} and summary["dual"]["decisions"]["fallback"] == {"high_entropy": 65, "ambiguous_silence": 240},
    "native freshness and advice": sum(int(r["fresh_peers"] or 0) for r in native if r["status"] == "verified") == 0 and sum(int(r["installed"] or 0) for r in native if r["status"] == "verified" and r["arm"] in {"local", "dual"}) == 0,
    "encoder pretraining": len(learning["dual"]["installs"]) == 5 and learning["dual"]["traffic"]["ml_bytes"] == 175436,
    "confusion matrices": all(sum(map(sum, x["matrix"])) == 439 and x["matrix"][0][1] == 60 and x["matrix"][1][1] == 45 for x in classes if x["arm"] in {"local", "dual"}),
    "figure numbering and files": sorted(map(int, re.findall(r"!\[Figure (\d+)\.", paper))) == list(range(1, 14)) and len(list((root / "manuscript/figures").glob("*.pdf"))) == 13,
    "table formatting": all(re.fullmatch(r"\|(?:\s*:?-{3,}:?\s*\|)+", line) for line in paper.splitlines() if line.startswith("|:") or line.startswith("|---")),
    "RQ verdicts": all(re.search(rf"\| RQ{i}:", paper) for i in range(1, 6)),
    "citation linkage": all(f"[{i}]" in paper for i in range(1, 13)) and len(re.findall(r"^\[\d+\] ", paper, flags=re.M)) == 12 and all("{" + key + "," in bib for key in verification),
}
for name, okay in checks.items():
    print(("PASS" if okay else "FAIL") + " " + name)
if not all(checks.values()):
    raise SystemExit(1)
