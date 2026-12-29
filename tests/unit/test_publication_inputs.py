"""Only disposable evidence trees are modified here."""
from hashlib import sha256
import json

import pytest

from tools import verify_publication as verifier


@pytest.fixture
def export(tmp_path, monkeypatch):
    inputs = {"FINAL_RESULTS.json": b'{"trials":[]}', "data/events.json.gz": b"compressed"}
    inputs.update({f"item{i}.txt": str(i).encode() for i in range(45)})
    (tmp_path / "data").mkdir()
    entries = []
    for name, value in inputs.items():
        (tmp_path / name).write_bytes(value)
        entries.append(f"{sha256(value).hexdigest()}  {name}\n")
    manifest = "".join(entries).encode()
    (tmp_path / "SHA256SUMS").write_bytes(manifest)
    monkeypatch.setattr(verifier, "MANIFEST", sha256(manifest).hexdigest())
    return tmp_path


@pytest.mark.parametrize("name,reason", [
    ("SHA256SUMS", "Pinned"),
    ("data/events.json", "Extra unlisted"),
    ("data/events.json.gz", "events.json.gz"),
    ("FINAL_RESULTS.json", "FINAL_RESULTS"),
])
def test_reject_untrusted_source(export, name, reason):
    (export / name).write_bytes(b"{}")
    with pytest.raises(ValueError, match=reason):
        verifier.check_files(export)


def test_missing_input(export):
    (export / "item42.txt").unlink()
    with pytest.raises(ValueError, match="missing"):
        verifier.check_files(export)


def test_verified_bytes_remain_bound_to_pass(export):
    checked = verifier.check_files(export)
    (export / "FINAL_RESULTS.json").write_bytes(b"{}")
    assert json.loads(checked["FINAL_RESULTS.json"]) == {"trials": []}
    with pytest.raises(ValueError, match="FINAL_RESULTS"):
        verifier.check_files(export)


def test_published_accounting_and_incomplete_ledger():
    checked = verifier.check_files(verifier.ROOT)
    rows = json.loads(checked["FINAL_RESULTS.json"])["trials"]
    verifier.check_runs(rows)
    with pytest.raises(ValueError, match="Configurations"):
        verifier.check_runs(rows[:-1])
