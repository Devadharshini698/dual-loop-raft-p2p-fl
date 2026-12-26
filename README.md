# Dual Loop Failure Discrimination for Raft Coordinated P2P FL

This repository is a lightweight deterministic research harness for studying crash-versus-link failure discrimination in Raft-coordinated peer-to-peer federated learning. It combines protocol-derived labels, a local online classifier, drift-aware encoder aggregation, safe timeout planning, and provisional-leader gating.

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

## Latest native validation

The reviewed Prompt 9.8B source passed **252 tests** with no warning summary in both
the active worktree and an isolated source snapshot. Five native Raft UDP peers
trained local classifiers, exchanged learned encoders, and installed committed
versions. A combined single-host Raft and Flower run recovered two logical
training rounds after delivered leader and ServerApp faults. Its final model
digest matched a compatible healthy run exactly.

This establishes process-level recovery with shared local SQLite storage. It
does **not** establish that ML advice improves recovery over standard Raft:
the final combined run applied no ML timer intervention. Independent-machine
checkpoint availability and physical-network fault tolerance remain unverified.
See the [remediation report](docs/NATIVE_ML_RECOVERY_REMEDIATION.md),
[source manifest](results/experiments/native_validation/ml-9.8b/source-manifest-final.json),
and [sanitized evidence manifest](results/experiments/native_validation/ml-9.8b/evidence-manifest-final.json).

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
