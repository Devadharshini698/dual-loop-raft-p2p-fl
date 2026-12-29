"""Pinned simulator development evidence, independent of native execution and demo state."""
import json
from pathlib import Path

from server.overview import COMMIT, _read

DIRECTORY = Path("results/revision11/11_2/development-52000-55019-v2")
FILES = {
    "classification.json": "1510fc90b2622e468bf706d7a493826ddd930194e8554ce60a845395ff64e8f0",
    "operational_summary.json": "eaf452526ccb4fe08c2cbfff236f0931d98aa6f4efbc5d43b87c796e6fb08391",
}
MODELS = {"M3_v2_local": "Local neural model", "M4_v2_dual": "Shared encoder",
          "M5_v2_logistic": "Logistic regression"}
POLICIES = {"standard": "Standard Raft", "matched_dual_v2": "Shared encoder",
            "witness_2_agreement": "Two-witness agreement"}


def classifier_evidence(root):
    scores, study = [json.loads(_read(root / DIRECTORY, name, digest))
                     for name, digest in FILES.items()]
    shared = scores["M4_v2_dual"]
    matrix = shared["uncalibrated"]["matrix"]
    support = list(map(sum, matrix))
    models = []
    for key, label in MODELS.items():
        row = scores[key]["uncalibrated"]
        if list(map(sum, row["matrix"])) != support or scores[key]["per_seed"].keys() != shared["per_seed"].keys():
            raise ValueError("Different populations")
        models.append(dict(name=label, f1=row["macro_f1"], balanced=row["balanced_accuracy"],
                           coverage=row["coverage"]))
    methods = study["methods"]
    funnel = methods["matched_dual_v2"]["funnel"]
    stages, rejects = funnel["stages"], funnel["rejection_reasons"]
    policies = [dict(name=name, trials=methods[key]["trials"], handovers=methods[key]["handovers"])
                for key, name in POLICIES.items()]
    return dict(commit=COMMIT, directory=DIRECTORY.as_posix(), files=FILES,
                models=models, seeds=len(shared["per_seed"]), observations=sum(support),
                crashes=support[1], recognized=matrix[1][1], links=support[0], confused=matrix[0][1],
                policies=policies, predicted=stages["prediction"], ambiguous=rejects["ambiguous_silence"],
                eligible=stages["agreement_passed"], entropy=rejects["high_entropy"],
                threshold=rejects["below_action_threshold"], installed=stages["installed"],
                superseded=stages["intervention_superseded"])
