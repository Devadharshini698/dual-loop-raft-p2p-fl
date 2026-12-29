# Dual Loop Failure Discrimination for Raft Coordinated P2P FL

This repository is a lightweight deterministic research harness for studying crash-versus-link failure discrimination in Raft-coordinated peer-to-peer federated learning. It combines protocol-derived labels, a local online classifier, drift-aware encoder aggregation, safe timeout planning, and provisional-leader gating.

## Revision 11.8B · Native recovery evidence

The [final audit](results/revision11/11_8b/final/FINAL_EXPERIMENTAL_AUDIT.md) accounts for 70 formal configurations on one Windows host. Five Raft peers coordinated manifests for five Flower clients.

| Cohort | Full training runs | Durable rounds |
|---|---:|---:|
| Five-seed recovery | 24/25 | 121/125 |
| Ten-round delivery | 9/17 | 110/170 |
| Extended faults | 27/28 | 136/140 |

The healthy seed-43 timeout, MR4-N2's nine-round stop and C4's prescribed safe stop remain in the denominators. The audit preserves original and reassessed outcomes for MR3-N2 and D10. All 332 available non-reference comparisons matched the corresponding healthy checkpoint. Recovery relied on surviving local storage and explicit runner resubmission where needed. This study used standard Raft and does not establish ML superiority or independent-host durability.

[Evidence ZIP](results/revision11/11_8b/Revision_11_8B_Evidence.zip) · [Trial records](results/revision11/11_8b/final/FINAL_RESULTS.csv) · [Figures](results/revision11/11_8b/final/FINAL_FIGURES.pdf) · [Hypotheses](results/revision11/11_8b/final/FINAL_HYPOTHESIS_VERDICTS.md) · [Reproduction guide](results/revision11/11_8b/final/FINAL_REPRODUCIBILITY.md)

Verify the published evidence offline from the repository root with Python 3.12.10 and NumPy 2.5.4.

```bash
python -B results/revision11/11_8b/final/verify.py
```

The [redaction index](results/revision11/11_8b/public_records/redactions.csv) maps historical records containing local paths to their public copies. Private machine logs, working databases and temporary execution directories remain outside the repository. The final audit supersedes earlier interim counts.

## Requirements

- Python 3.11 or newer
- NumPy
- pytest for tests
- Flower 1.40.0 for the judge-facing P2P FL adapter

The judge setup installs Flower and uses its real `NumPyClient`, `FedAvg`, and
weighted aggregation implementation. A compatibility shim remains available
for dependency-constrained environments, but fallback operation is disclosed
prominently in the Observatory and is never silent.

Install the lightweight test and runtime dependencies with:

```bash
python -m pip install -r requirements.txt
```

## Current research status

**Revision 11.2 development comparison:** the optional delayed-evidence labeler
improved agreement among resolved labels but halved label coverage and supplied
fewer correct labels per candidate. On independent classification seeds, a
lightweight logistic comparator outperformed the V2 neural models. In 840
matched simulator recovery trials, witness-only advice installed more useful
timeouts and had fewer unnecessary handovers than either V2 ML treatment;
the V2 local treatment installed none. These are negative development results,
not a claim of native or physical performance. See the [label root cause](docs/REVISION_11_2_LABEL_ROOT_CAUSE.md),
[feature audit](docs/REVISION_11_2_FEATURE_CONSISTENCY.md), [classifier comparison](docs/REVISION_11_2_CLASSIFIER_COMPARISON.md),
[operational evaluation](docs/REVISION_11_2_OPERATIONAL_EVALUATION.md) and [reproduction record](docs/REVISION_11_2_REPRODUCTION.md).
The full suite remains blocked by this Windows sandbox's pytest temporary-folder
permissions; focused revised regressions pass. The earlier clean 270-test
result below is historical and is not a verification of this new revision.

**Revision 11.1 development audit:** the original witness-versus-ML comparison
used different witness eligibility rules, and its `online_updates` field was a
cumulative counter containing pretrained samples. The new [matched-baseline
report](docs/REVISION_11_1_MATCHED_BASELINES.md) and [integrity audit](docs/REVISION_11_1_RESEARCH_INTEGRITY_AUDIT.md)
retain the historical evidence while testing six explicitly matched treatments.
The 420 new simulator trials show no installed ML advice in this diagnostic
cohort; they do not establish ML recovery superiority. The full regression
suite remains blocked in this sandbox by a pytest temporary-directory ACL
error; see the [reproduction report](docs/REVISION_11_1_REPRODUCTION.md).

The [evidence-aligned manuscript draft](manuscript/main.pdf) and its
[editable source](manuscript/main.md) summarize the final research findings.
The [claim ledger](docs/FINAL_MANUSCRIPT_CLAIM_LEDGER.md),
[reproduction guide](docs/FINAL_REPRODUCTION_GUIDE.md), and
[publication-readiness report](docs/PUBLICATION_READINESS_REPORT.md) identify
the evidence and remaining venue review. The PDF is an offline content-review
preview, not a LaTeX-compiled paper. The twelve named scholarly records have
checked metadata; a broader literature survey and supervisor review remain.

The final Prompt 10 virtual-clock comparison completed **600/600 predeclared
trials** across 30 independent seeds, five conditions and four treatments.
Witness corroboration avoided four live-leader handovers under delay and
asymmetric loss, while full leader isolation remained difficult. Local and
dual-loop ML made no operational advisory actions in that comparison; the dual
classifier's held-out macro-F1 was lower than the comparable local model's.
See the [final protocol](docs/FINAL_EVALUATION_PROTOCOL.md), [statistical results](docs/FINAL_STATISTICAL_EVALUATION.md),
[classifier results](docs/FINAL_CLASSIFIER_EVALUATION.md) and [research verdicts](docs/RESEARCH_QUESTION_VERDICTS.md).
These are simulated results and are not pooled with the native evidence below.

The frozen 9.8E study attempted **40 matched single-host native trials** across five
independent seeds. A separately documented process-name verifier correction left
**35 verified recoveries and five pre-fault Flower failures**. Local learning and
Raft-committed collaborative encoder installation occurred, but no ML timeout
intervention was installed during the measured faults. The evidence supports a
research focus on uncertainty-aware, consensus-preserving recovery; it does not
establish ML recovery superiority. Recovery used actual local Raft and Flower
processes with shared local SQLite storage and explicit Flower resubmission.

The project `.venv` passed **270 regression tests with zero warnings** after
the final evaluation. The Python
bounded safety checker explored 103,000 abstract states through depth seven;
TLC was not executed because the tool JAR is absent. Independent physical-machine
experiments are intentionally deferred. See the [matched results](docs/NATIVE_MATCHED_EVALUATION_RESULTS.md),
[research decision](docs/RESEARCH_DIRECTION_DECISION.md), [formal report](docs/FINAL_FORMAL_VERIFICATION_REPORT.md)
and [scope statement](docs/RESEARCH_SCOPE_AND_LIMITATIONS.md). The older
[9.8B report](docs/NATIVE_ML_RECOVERY_REMEDIATION.md) remains historical evidence.

## Verify the implementation

```bash
pytest -v
python run_evaluation.py
```

Each evaluation creates a new `results/rq/<run-id>/` directory containing
`rq_summary.md`, `rq_metrics.csv`, `rq1_4_observations.json` and `rq5_trials.json`.
The accompanying provenance files record the seed, method, Git HEAD, source
hashes and artifact checksums. See the [scientific integrity report](docs/SCIENTIFIC_INTEGRITY_REPORT.md)
for validity limits and historical results that require reruns. The
[data leakage report](docs/DATA_LEAKAGE_REPORT.md) supersedes earlier
accuracy and F1 interpretations. It documents the three-class taxonomy,
the separate scoring ledger, delayed updates and independent Flower splits.
The old flat
files are historical. The dashboard reads the latest verified RQ artifact.
Use `python run_repeated_evaluation.py --runs 30 --seed 42` for a multi-seed
study. The two-seed smoke tests only validate the reporting pipeline.

## Training-aware recovery experiment

Run `python run_recovery_replay.py` to compare the current gate, a fixed witness
wait with buffering, and a wait based on remaining local training time. The
simulator replays the same interruptions under all three policies. Each completed
round must match uninterrupted FedAvg, including when a client retries an update
whose acknowledgement was lost. See [the historical experiment and results](docs/RECOVERY_REPLAY.md).

## Run the judge demonstration

```bash
python run_live_demo.py
```

The illustrative demonstration uses prescribed inputs and walks through protocol self-labelling, local drift detection,
safe link-versus-crash planning, provisional FL update handover, and final P2P
training accuracy. It runs the real implementation with seed 42 and saves its
machine-readable evidence to `results/experiments/demo/<run-id>/live_demo.json`. For a quick automated
run without presentation pauses, use:

```bash
python run_live_demo.py --pause 0 --no-color
```

For a judge session, first run `pytest -q`, then run the live demonstration,
and finish with `python run_evaluation.py` to show the complete RQ tables.

## Launch the Option B Judge Observatory

The repository includes a polished FastAPI + WebSocket + React/Tailwind/Cytoscape
dashboard. Its illustrative playback uses scripted leader changes, probabilities
and witness evidence alongside computed component outputs. Research panels read saved results. The core research modules remain dependency-light; web packages
are isolated in optional adapter files.

```bash
python -m pip install -r requirements-showcase.txt
cd frontend
npm install
npm run build
cd ..
python run_observatory.py
```

Open `http://127.0.0.1:8501`. The launcher normally opens it automatically.
Use `--no-browser` when running headlessly.

The header reports `FLOWER SDK ACTIVE` with the loaded version. If Flower is
unavailable, an accessible warning popup states that the compatibility fallback
is active and a persistent amber fallback badge remains visible after dismissal.
This is Flower-backed in-process FedAvg; it does not claim a separate Flower
SuperLink or gRPC deployment.

Judge Mode provides synchronized Standard Raft and Dual-Loop topologies, four
fault presets, step-by-step playback, the ten telemetry features, the frozen
Horizon-H evidence queue, drift and convergence plots, safety-bound timeout
decisions, FL handover state, all ten fail-closed checks, and the seeded RQ1–RQ5
benchmark explorer. The interface separates illustrative playback from saved simulation studies and
single-host process evidence. A missing study appears as unavailable.

The backend contracts are available at:

- `GET /api/health`
- `GET /api/rq-results`
- `POST /api/run-live-checks`
- `WS /ws/observatory`

## Project structure

- `src/core`: virtual time, deterministic network faults, and Raft
- `src/ml`: telemetry, self-labelling, fast local learning, and slow federated aggregation
- `src/fl`: safe planning, provisional aggregation, and the synthetic P2P FL workload
- `src/baselines`: fixed-timeout, phi-accrual, SWIM/Lifeguard, bandit, and offline ML baselines
- `tests`: unit, safety-property, and seeded end-to-end RQ tests

## Reproducibility scope

The RQ tables are deterministic synthetic benchmarks for validating the implementation and experimental pipeline. They are not measurements from a physical deployment and should not be presented as such. Before publication, rerun the same metrics on the intended emulation and edge-device testbeds with repeated seeds, confidence intervals, and significance tests.

## Physical laboratory adapter

The optional `physical_testbed/` package adds a monotonic scheduler, real UDP
Raft transport, atomic boot/term/vote/log persistence, append-only JSONL evidence,
recoverable `tc netem` fault control, and deployable Flower `ClientApp`/`ServerApp`
components. Real heartbeat and witness evidence feeds the telemetry extractor,
self-labeller, and local fast loop. Flower aggregation is gated by a
majority-agreed Raft term and leader.

Run the single-host real-socket preflight with:

```bash
python run_physical_demo.py
flwr build --app flowerapp
```

On Windows PowerShell, enable UTF-8 if the Flower CLI cannot print its success
emoji: `$env:PYTHONUTF8='1'; flwr build --app flowerapp`.

This preflight is not presented as a multi-machine result. Follow
[`PHYSICAL_TESTBED.md`](PHYSICAL_TESTBED.md) to deploy five independent peers in
the college laboratory, inject controlled faults, and validate the evidence.

## License

MIT License. See `LICENSE`.

## Formal safety check

Run `python formal/check_raft_safety.py` to explore the bounded three-node model. The model checks election safety, term monotonicity, committed-log prefixes, and verifies that ML timeout advice cannot change voting state. The companion TLA+ specification is in `formal/DualLoopRaft.tla`.
