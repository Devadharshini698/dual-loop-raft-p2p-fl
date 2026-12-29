"""Disposable Windows schedule contention tests. No Raft or Flower runs."""
import json
import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

import pytest

from physical_testbed.store import replace_file
from run_loopback_peer import read_outage


def event(n):
    return {"id": str(n), "from": "node1", "to": ["node2"], "start": n, "end": n + 100}


@pytest.fixture
def files():
    root = Path("work") / ("schedule-" + uuid4().hex)
    root.mkdir(parents=True)
    path, temp = root / "outage.json", root / "outage.tmp"
    try:
        path.write_text(json.dumps(event(1)), encoding="utf8")
        temp.write_text(json.dumps(event(2)), encoding="utf8")
        yield path, temp
    finally:
        temp.unlink(missing_ok=True)
        path.unlink(missing_ok=True)
        root.rmdir()


def test_cooperating_process_cannot_publish_inside_windows_read(files, monkeypatch):
    path, temp = files
    old = Path.read_text
    child = """
from physical_testbed.store import replace_file
import sys
try:
    replace_file(sys.argv[1], sys.argv[2])
except TimeoutError as exc:
    if not str(exc).startswith('schedule busy'):
        raise
else:
    raise AssertionError('writer entered an occupied Windows schedule section')
"""

    def intercept(self, *args, **kwargs):
        if self == path and os.name == "nt":
            # The reader owns the mutex but has not opened a filesystem handle yet.
            subprocess.run([sys.executable, "-B", "-c", child, str(temp.absolute()),
                            str(path.absolute()).upper()], check=True, timeout=20)
        return old(self, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "read_text", intercept)
        assert read_outage(path) == (event(1), ["node2"])
    replace_file(temp, path)
    assert read_outage(path) == (event(2), ["node2"])
    assert not temp.exists()


def test_failed_publication_retains_both_snapshots(files, monkeypatch):
    path, temp = files

    def deny(source, target):
        raise PermissionError(13, "access denied", str(target))

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", deny)
        with pytest.raises(PermissionError) as exc:
            replace_file(temp, path)
        assert exc.value.errno == 13 and exc.value.filename == str(path)
    assert read_outage(path)[0] == event(1)
    assert json.loads(temp.read_text()) == event(2)
    replace_file(temp, path)
    assert read_outage(path)[0] == event(2)


def test_external_reader_conflict_surfaces_and_cleans_up(files):
    path, temp = files
    if os.name == "nt":
        with path.open("rb") as handle:
            with pytest.raises(PermissionError):
                replace_file(temp, path)
            assert json.load(handle) == event(1)
    replace_file(temp, path)
    assert read_outage(path)[0] == event(2)


def test_exception_releases_reader_for_other_thread(files, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    path, temp = files

    def deny(*args, **kwargs):
        raise PermissionError(13, "denied", str(path))

    with monkeypatch.context() as patch:
        patch.setattr(Path, "read_text", deny)
        with pytest.raises(PermissionError):
            read_outage(path)
    with ThreadPoolExecutor(max_workers=1) as pool:
        pool.submit(replace_file, temp, path).result(timeout=5)
    assert read_outage(path)[0] == event(2)


def test_partial_or_invalid_schedule_never_accepted(files):
    path, temp = files
    temp.write_text('{"start":', encoding="utf8")
    assert read_outage(path)[0] == event(1)
    replace_file(temp, path)
    with pytest.raises(json.JSONDecodeError):
        read_outage(path)
    temp.write_text(json.dumps(dict(event(2), end=2)), encoding="utf8")
    replace_file(temp, path)
    with pytest.raises(ValueError, match="invalid outage schedule"):
        read_outage(path)
