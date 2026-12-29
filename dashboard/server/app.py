"""FastAPI and bidirectional WebSocket host for the Judge Observatory."""

from __future__ import annotations

import ast
import asyncio
import csv
import json
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from server import PROJECT
from server.classifier_evidence import classifier_evidence
from server.records import records
from server.traces import traces
from server.overview import identity_example, load_overview
from experiment_artifacts import latest
from run_live_demo import build_demo, evaluate_checks
from server.sim_bridge import ObservatoryBridge, SCENARIOS
from src.fl.p2p_fl_task import flower_runtime_status


ROOT = PROJECT
DIST = Path(__file__).resolve().parents[1] / "frontend" / "dist"
bridge = ObservatoryBridge(seed=42)
clients: set[WebSocket] = set()


class PlaybackRequest(BaseModel):
    action: str
    speed: float | None = None
    ticks: int = 1


def _parametrized_cases(decorator: ast.expr) -> int:
    if not isinstance(decorator, ast.Call):
        return 1
    name = getattr(decorator.func, "attr", "")
    if name != "parametrize" or len(decorator.args) < 2:
        return 1
    try:
        values = ast.literal_eval(decorator.args[1])
    except (ValueError, TypeError):
        return 1
    return len(values) if isinstance(values, (list, tuple)) else 1


def _test_inventory() -> int:
    """Count collected-style test cases without importing the test modules."""
    count = 0
    for path in (ROOT / "tests").rglob("test_*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
                cases = 1
                for decorator in node.decorator_list:
                    cases *= _parametrized_cases(decorator)
                count += cases
    return count


def _dashboard_file(path: str) -> Path:
    root = DIST.resolve()
    candidate = (root / path).resolve()
    if candidate.is_relative_to(root) and candidate.is_file():
        return candidate
    return root / "index.html"


# Select the same simulator studies as the reviewed dashboard, regardless of checkout time.
STUDIES = {
    "rq": "13aab7fb4c25428ab81c27e0a65a8541",
    "experiments/matched": "7946c708e4e04b52b459eda00c9fc64e",
    "experiments/recovery_classifier": "07f1103aa8c644ac91bcba50b849bc2d",
}


def _study(directory, name):
    folder = ROOT / "results" / directory
    if ROOT != PROJECT:  # An explicitly supplied working dataset has its own provenance.
        return latest(folder, name)
    manifest = folder / STUDIES[directory] / name
    if not manifest.is_file():
        raise HTTPException(503, "Published simulator study is missing")
    return manifest


def _verified_file(path: Path) -> dict:
    from hashlib import sha256
    try:
        manifest = path.with_name(path.name + ".provenance.json")
        metadata = json.loads(manifest.read_text(encoding="utf8"))
        data = path.read_bytes()
        # These historical CSV sidecars hash the original Windows serialization.
        if path.suffix == ".csv" and path.parent.name in STUDIES.values() and b"\r" not in data:
            data = data.replace(b"\n", b"\r\n")
        if metadata["artifact"] != path.name or sha256(data).hexdigest() != metadata["sha256"]:
            raise HTTPException(409, "Artifact checksum mismatch")
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise HTTPException(409, "Experiment artifact or provenance unavailable") from error
    return metadata


def _rq_payload() -> dict[str, Any]:
    path = _study("rq", "rq_metrics.csv.provenance.json")
    if path is None:
        return {"seed": None, "metrics": [], "qualification": "Run python run_evaluation.py"}
    metrics = path.parent / "rq_metrics.csv"
    metadata = _verified_file(metrics)
    with metrics.open(encoding="utf8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        row["value"] = float(row["value"]) if row["value"] else None
    return {"seed": metadata["seed"], "run_id": path.parent.name, "metrics": rows, "provenance": metadata,
            "qualification": "Measured simulation. Unavailable values are missing observations."}


async def broadcast(state: dict) -> None:
    stale: list[WebSocket] = []
    for client in tuple(clients):
        try:
            await client.send_json(state)
        except Exception:
            stale.append(client)
    for client in stale:
        clients.discard(client)


async def simulation_loop() -> None:
    while True:
        await broadcast(bridge.tick())
        await asyncio.sleep(max(.025, .2 / bridge.speed))


@asynccontextmanager
async def lifespan(_: FastAPI):
    task = asyncio.create_task(simulation_loop())
    yield
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task


app = FastAPI(title="Raft Research Observatory", version="1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])


def _public_archive(loader):
    try:
        return loader(ROOT)
    except (KeyError, ValueError, TypeError, IndexError, StopIteration, OSError, csv.Error) as exc:
        raise HTTPException(409, "Revision 11.8B public evidence is incomplete or inconsistent") from exc


@app.get("/api/formal-classifiers")
def simulator_classifiers():
    return _public_archive(classifier_evidence)


@app.get("/api/dashboard-info")
def dashboard_info():
    from server.overview import COMMIT
    from hashlib import sha256
    return {"release": "12.5", "commit": COMMIT,
            "build": sha256((DIST / "index.html").read_bytes()).hexdigest()}


@app.get("/api/formal-records")
def formal_records():
    return _public_archive(records)


@app.get("/api/formal-traces")
def formal_traces():
    return _public_archive(traces)


@app.get("/api/identity-example")
def retained_identity():
    return identity_example(ROOT)


@app.get("/api/research-overview")
def research_overview():
    return load_overview(ROOT)


@app.get("/api/loopback-evidence")
def loopback_evidence():
    """Read the latest local experiment without exposing arbitrary file paths."""
    marker = max((ROOT / "work").glob("loopback-*/outage.json"),
                 key=lambda p: p.stat().st_mtime, default=None)
    if marker is None:
        return None
    run = marker.parent
    outage = json.loads(marker.read_text())
    result = run / "matched_resume_evidence.json"
    peers, replies, drops = {}, [], 0
    for path in (run / "runs" / "demo").glob("node*.jsonl"):
        with path.open(encoding="utf8") as stream:
            for line in stream:
                if not line.endswith("\n"):
                    break
                event = json.loads(line)
                if event["event"] == "status":
                    peers[path.stem] = {k: event[k] for k in ("role", "term", "commit_index", "utc")}
                elif event["event"] == "emulated_drop":
                    drops += 1
                elif event["event"] == "witness_reply":
                    replies.append(event)
    replies.sort(key=lambda e: e["utc"])
    summary = json.loads(result.read_text()) if result.exists() else {}
    current = latest(ROOT / "results/experiments/native", "native_validation.json.provenance.json")
    study = current.parent / "native_validation.json" if current else ROOT / "results/legacy/pre-integrity/matched/native_validation.json"
    if current:
        _verified_file(study)
    history = json.loads(study.read_text()) if study.exists() else {}
    verified = {item["run"]: item for item in history.get("runs", [])}
    comparisons = []
    for attempt in history.get("attempts", []):
        evidence = verified.get(attempt["run"])
        comparisons.append(dict(case=attempt["case"], mode=attempt["mode"],
                                run=attempt["run"], duration_ms=attempt["plan"]["duration_ms"],
                                verified=evidence is not None and attempt["status"] == 0,
                                accuracy=evidence["verified"]["accuracy"] if evidence else None,
                                accuracy_split=evidence["verified"].get("accuracy_split", "legacy_training_shard") if evidence else None,
                                drops=evidence["drops"] if evidence else None))
    return dict(run=run.name, historical=current is None, source=outage["from"], target=outage["to"],
                comparisons=comparisons,
                duration_ms=(outage["end"]-outage["start"])//1000000, drops=drops,
                peers=peers, replies=replies[-5:], count=len(replies),
                matched=summary.get("matched"), rounds=summary.get("rounds", []))


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "seed": 42, "test_count": _test_inventory(),
            "test_count_kind": "discoverable repository cases",
            "flower_runtime": flower_runtime_status(),
            "runtime_modes": ["simulation"]}


@app.get("/api/rq-results")
def rq_results() -> dict:
    return _rq_payload()


@app.get("/api/recovery-comparison")
def recovery_comparison() -> dict:
    current = _study("experiments/recovery_classifier", "summary.csv.provenance.json")
    directory = current.parent if current else ROOT / "results/legacy/pre-integrity/recovery_classifier"
    data = {"historical": current is None}
    for name in ("summary", "trials"):
        if current:
            data["provenance"] = _verified_file(directory / f"{name}.csv")
        try:
            with (directory / f"{name}.csv").open(encoding="utf-8", newline="") as stream:
                data[name] = list(csv.DictReader(stream))
        except FileNotFoundError as error:
            raise HTTPException(404, "Recovery comparison has not been generated") from error
    return data


@app.get("/api/matched-study")
def matched_study() -> dict:
    current = _study("experiments/matched", "summary.json.provenance.json")
    path = current.parent / "summary.json" if current else ROOT / "results/legacy/pre-integrity/matched/summary.json"
    if not path.is_file():
        raise HTTPException(404, "Run python run_matched_study.py to generate the comparison.")
    metadata = _verified_file(path) if current else None
    data = json.loads(path.read_text(encoding="utf-8"))
    data["historical"] = current is None
    if current:
        data["provenance"] = metadata
    return data


@app.post("/api/run-live-checks")
def run_live_checks() -> dict:
    report = build_demo(42)
    checks = evaluate_checks(report)
    return {"seed": 42, "mode": "illustrative_demo",
            "passed": all(check["status"] == "PASS" for check in checks),
            "checks": checks,
            "evidence": report, "flower_runtime": flower_runtime_status()}


@app.get("/api/state")
def state() -> dict:
    return bridge.snapshot()


@app.get("/api/scenarios")
def scenarios() -> dict:
    return SCENARIOS


@app.post("/api/scenario/{scenario}")
async def choose_scenario(scenario: str) -> dict:
    try:
        result = bridge.reset(scenario)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    await broadcast(result)
    return result


@app.post("/api/control")
async def playback(request: PlaybackRequest) -> dict:
    if request.action == "reset":
        result = bridge.reset(bridge.scenario)
    elif request.action == "step":
        result = await _apply_command({"action": "step", "ticks": request.ticks})
    elif request.action in {"play", "pause", "speed"}:
        result = bridge.set_playback(request.action, request.speed)
    else:
        raise HTTPException(status_code=400, detail=f"unknown action: {request.action}")
    await broadcast(result)
    return result


def _preset_name(preset_id: str) -> str:
    presets = {"preset_1_ambiguity": "ambiguous", "preset_2_drift": "drift",
               "preset_3_handover": "leader", "full_10_checks": "ambiguous"}
    if preset_id not in presets:
        raise ValueError(f"unknown preset: {preset_id}")
    return presets[preset_id]


async def _apply_command(command: dict[str, Any]) -> dict:
    action = command.get("action")
    if action == "play":
        speed_ms = max(25, float(command.get("speed_ms", 100)))
        return bridge.set_playback("play", 100 / speed_ms)
    if action == "speed":
        return bridge.set_playback("speed", float(command["speed"]))
    if action == "pause":
        return bridge.set_playback("pause")
    if action == "step":
        result = bridge.set_playback("pause")
        for _ in range(max(1, min(100, int(command.get("ticks", 1))))):
            result = bridge.set_playback("step")
        return result
    if action == "reset":
        return bridge.reset(bridge.scenario)
    if action == "load_preset":
        return bridge.reset(_preset_name(str(command.get("preset_id"))))
    if action == "inject_fault":
        mapping = {"LINK_FAILURE": "ambiguous", "CRASH_LEADER": "leader",
                   "CONCEPT_DRIFT": "drift", "AMBIGUOUS_ISOLATION": "isolation"}
        fault = str(command.get("fault_type"))
        if fault not in mapping:
            raise ValueError(f"unknown fault type: {fault}")
        return bridge.reset(mapping[fault])
    raise ValueError(f"unknown action: {action}")


@app.websocket("/ws/observatory")
async def observatory(websocket: WebSocket) -> None:
    await websocket.accept()
    clients.add(websocket)
    await websocket.send_json(bridge.snapshot())
    try:
        while True:
            command = await websocket.receive_json()
            try:
                result = await _apply_command(command)
                await broadcast(result)
            except ValueError as error:
                await websocket.send_json({"error": str(error)})
    except WebSocketDisconnect:
        clients.discard(websocket)


if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}")
    def dashboard(path: str = "") -> FileResponse:
        return FileResponse(_dashboard_file(path))
