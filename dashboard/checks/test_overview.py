"""Focused dashboard checks against the existing revision, with no new research trials."""
import hashlib
import json
from pathlib import Path

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from server import PROJECT
from server.app import app, DIST
from server.overview import EXPORT, SOURCES, load_overview


def test_assets_and_overview_are_isolated():
    assert DIST == Path(__file__).resolve().parents[1] / "frontend/dist"
    with TestClient(app) as client:
        response = client.get("/")
        assert "Application-Aware Fault Recovery" in response.text
        assert client.post("/api/research-overview").status_code == 405
        res = client.get("/api/research-overview")
        assert res.status_code == 200
    assert res.json()["totals"] == {
        "runs": 70, "full": 60, "completed": 367, "physical_manifests": 369, "members": 1835,
        "acknowledged": 1660, "pending": 49, "unauthorized_observed": 0, "duplicate_logical_observed": 0,
        "compared": 332, "exact": 332, "interrupted": 15, "recovered": 15,
    }


def test_schedules_preserve_unfinished_runs_and_framing():
    data = load_overview(PROJECT)
    pairs = data["schedules"]
    assert [s["direct"] for s in pairs] == [10, 2, 1, 2, 0, 2, 2, 10]
    assert [s["relay"] for s in pairs] == [10, 10, 10, 9, 10, 10, 2, 10]
    assert {s["seed"] for s in pairs} == {42}
    assert sum(s["target"] for s in pairs) == 80
    assert data["costs"] == {"N1": 238519, "N2": 540626}
    assert [(c["full"], c["runs"], c["checkpoints"], c["target"]) for c in data["cohorts"]] == [
        (24,25,121,125), (9,17,110,170), (27,28,136,140)]


@pytest.mark.parametrize("name", ["SHA256SUMS", *SOURCES])
@pytest.mark.parametrize("missing", [True, False])
def test_missing_or_modified_source_never_uses_fixtures(monkeypatch, name, missing):
    real = Path.read_bytes
    def fixture(path):
        if path == PROJECT / EXPORT / name:
            if missing:
                raise FileNotFoundError(name)
            return b"corrupt"
        return real(path)
    monkeypatch.setattr(Path, "read_bytes", fixture)
    with pytest.raises(HTTPException) as caught:
        load_overview(PROJECT)
    assert name in caught.value.detail
    assert caught.value.status_code == (503 if missing else 409)


def test_original_dashboard_and_export_bytes_unchanged():
    before = json.loads(Path(__file__).with_name("originals.json").read_text())
    assert len(before) == 143
    changed = []
    for name, digest in before.items():
        data = (PROJECT / name).read_bytes()
        if not name.startswith("results/"):
            data = data.replace(b"\r\n", b"\n")
        if hashlib.sha256(data).hexdigest() != digest:
            changed.append(name)
    assert not changed
