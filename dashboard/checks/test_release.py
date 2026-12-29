"""Dashboard-only release tests. No native worker or experimental trial starts."""
from datetime import datetime
from hashlib import sha256
import re

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from importlib.util import module_from_spec, spec_from_file_location
from server import PROJECT
from server.app import DIST, app
from server.classifier_evidence import DIRECTORY, FILES, classifier_evidence
from server.overview import COMMIT
from server.traces import traces


def test_held_out_and_operational_populations():
    with TestClient(app) as client:
        r = client.get('/api/formal-classifiers')
        assert r.status_code == 200
        assert client.post('/api/formal-classifiers').status_code == 405
    study = r.json()
    assert study['seeds'] == 30 and study['observations'] == 2623
    assert [(round(m['f1'], 3), round(m['balanced'], 3), round(100*m['coverage'], 1))
            for m in study['models']] == [(.626, .731, 85.7), (.651, .751, 82.6), (.743, .805, 30.0)]
    assert [study[k] for k in ('crashes','recognized','confused','links')] == [270,270,360,889]
    assert [study[k] for k in ('predicted','ambiguous','eligible','entropy','threshold',
                               'installed','superseded')] == [304,240,64,3,54,7,7]
    assert [(p['handovers'],p['trials']) for p in study['policies']] == [(6,140),(6,140),(0,140)]


def test_missing_or_changed_file_fails_closed(tmp_path):
    (tmp_path / DIRECTORY).mkdir(parents=True)
    for name in FILES:
        p = tmp_path / DIRECTORY / name
        for exists in (False, True):
            if exists:
                p.write_text('{}')
            with pytest.raises(HTTPException) as err:
                classifier_evidence(tmp_path)
            assert err.value.status_code == (409 if exists else 503)
        p.write_bytes((PROJECT / DIRECTORY / name).read_bytes())


def test_two_clock_conventions():
    t = traces(PROJECT)['cases']['M/MR3-N2']
    utc = {e['code']:datetime.fromisoformat(e['utc']) for e in t['events']}
    a, b = utc['DIRECT_FAILURE'], utc['MEMBERSHIP_SELECTED']
    us = (b-a)//datetime.resolution
    assert us == 6673469 and round(us/1000) == 6673
    assert round(b.timestamp()*1000)-round(a.timestamp()*1000) == 6674
    assert (utc['CHECKPOINT_PERSISTED']-a)//datetime.resolution == 6939081
    assert t['monotonic'] == 6937


def test_current_assets_and_launcher_identity():
    with TestClient(app) as client:
        index = client.get('/').content
        assert client.get('/api/dashboard-info').json() == dict(
            release='12.5',commit=COMMIT,build=sha256(index).hexdigest())
        paths = re.findall(r'(?:src|href)="([^"]+)"', index.decode())
        assert paths
        for path in paths:
            if not path.startswith('data:'):
                assert path.startswith('/assets/') and (DIST / path[1:]).is_file()


def test_unrelated_listener_is_never_reused(monkeypatch):
    from io import BytesIO
    class OtherService:
        def open(self, *_args, **_kwargs):
            return BytesIO(b'{"release":"12.5"}')
    spec = spec_from_file_location("isolated_launcher", DIST.parents[1] / "run_observatory.py")
    launcher = module_from_spec(spec)
    spec.loader.exec_module(launcher)
    monkeypatch.setattr(launcher, "build_opener", lambda *_: OtherService())
    assert not launcher.verified('http://127.0.0.1:8512')


def test_reviewed_simulator_panels_and_csv_serialization(tmp_path):
    from server.app import STUDIES, _verified_file
    with TestClient(app) as client:
        assert client.get("/api/rq-results").json()["run_id"] == STUDIES["rq"]
        assert client.get("/api/matched-study").json()["seeds"] == [300, 301]
        assert client.get("/api/recovery-comparison").json()["trials"]
    folder = tmp_path / STUDIES["rq"]
    folder.mkdir()
    name = "rq_metrics.csv"
    path = folder / name
    original = PROJECT / "results" / "rq" / folder.name
    sidecar = name + ".provenance.json"
    (folder / sidecar).write_bytes((original / sidecar).read_bytes())
    lf = (original / name).read_bytes().replace(b"\r\n", b"\n")
    for raw in (lf, lf.replace(b"\n", b"\r\n")):
        path.write_bytes(raw)
        assert _verified_file(path)["artifact"] == name
    path.write_bytes(lf + b"corruption")
    with pytest.raises(HTTPException) as exc:
        _verified_file(path)
    assert exc.value.status_code == 409


def test_reviewed_study_selection_ignores_file_times(tmp_path, monkeypatch):
    import importlib
    import os
    module = importlib.import_module("server.app")
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(module, "PROJECT", tmp_path)
    for folder, selected in module.STUDIES.items():
        base = tmp_path / "results" / folder
        for name in (selected, "unrelated"):
            (base / name).mkdir(parents=True)
            (base / name / "metadata").write_bytes(b"{}")
        target = base / selected / "metadata"
        for stamp, other in [(10, 100), (100, 10)]:
            os.utime(target, (stamp, stamp))
            os.utime(base / "unrelated" / "metadata", (other, other))
            assert module._study(folder, "metadata") == target
        target.unlink()
        with pytest.raises(HTTPException) as missing:
            module._study(folder, "metadata")
        assert missing.value.status_code == 503


def test_archive_never_substitutes_loose_json(tmp_path):
    from server.records import Archive, EXPORT
    root = tmp_path / EXPORT
    (root / "data").mkdir(parents=True)
    for name in ("SHA256SUMS", "data/prefix.json.gz"):
        (root / name).write_bytes((PROJECT / EXPORT / name).read_bytes())
    packed = root / "data/prefix.json.gz"
    (root / "data/prefix.json").write_bytes(b"{}")
    reader = Archive(tmp_path)
    assert reader.read("data/prefix.json.gz") == packed.read_bytes()
    packed.write_bytes(b"broken")
    with pytest.raises(HTTPException) as damaged:
        reader.read("data/prefix.json.gz")
    assert damaged.value.status_code == 409
