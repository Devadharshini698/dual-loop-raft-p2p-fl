"""Atomic stable state and append-only evidence storage."""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4


@contextmanager
def schedule_access(path):
    """Serialize only the open/read/close and publication of a local Windows schedule."""
    if os.name != "nt":
        yield
        return
    import ctypes
    from ctypes import wintypes as w

    key = os.path.normcase(os.path.abspath(path)).encode("utf-16-le")
    name = "Local\\raft-outage-" + hashlib.sha256(key).hexdigest()
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.argtypes = [w.LPVOID, w.BOOL, w.LPCWSTR]
    kernel.CreateMutexW.restype = w.HANDLE
    kernel.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
    kernel.WaitForSingleObject.restype = w.DWORD
    kernel.ReleaseMutex.argtypes = kernel.CloseHandle.argtypes = [w.HANDLE]
    handle = kernel.CreateMutexW(None, False, name)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        status = kernel.WaitForSingleObject(handle, 1000)
        if status == 258:  # WAIT_TIMEOUT, never proceed without ownership
            raise TimeoutError(f"schedule busy: {path}")
        if status not in (0, 128):  # WAIT_ABANDONED also transfers ownership
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            yield
        finally:
            if not kernel.ReleaseMutex(handle):
                raise ctypes.WinError(ctypes.get_last_error())
    finally:
        kernel.CloseHandle(handle)


def replace_file(source, target):
    if os.name == "nt" and os.path.basename(target).lower() == "outage.json":
        with schedule_access(target):
            return _replace_file(source, target)
    return _replace_file(source, target)


def _replace_file(source, target):
    """Retry transient sharing violations from concurrent Windows readers."""
    for attempt in range(10):
        try:
            os.replace(source, target)
            return
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(.01)


class StableStateStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._last_durable: str | None = None
        self.durable_writes = 0
        self.unchanged_writes_skipped = 0

    def read(self) -> dict[str, Any]:
        with self._lock:
            if not self.path.exists():
                return {}
            return json.loads(self.path.read_text(encoding="utf-8"))

    def start_incarnation(self) -> int:
        state = self.read()
        state["boot_id"] = int(state.get("boot_id", 0)) + 1
        self._write(state)
        return int(state["boot_id"])

    def save_raft(self, term: int, voted_for: str | None, log: list,
                  commit_index: int, boot_id: int, snapshot=None) -> None:
        state = {
            "boot_id": int(boot_id), "current_term": int(term),
            "voted_for": voted_for, "commit_index": int(commit_index),
            "log": [[int(entry.term), entry.value] for entry in log],
        }
        if snapshot is not None:
            state['snapshot'] = snapshot
        self._write(state)

    def _write(self, state: dict[str, Any]) -> None:
        encoded = json.dumps(state, separators=(",", ":"), allow_nan=False)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        with self._lock:
            if encoded == self._last_durable:
                self.unchanged_writes_skipped += 1
                return
            with temporary.open("w", encoding="utf-8") as stream:
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            replace_file(temporary, self.path)
            self._last_durable = encoded
            self.durable_writes += 1


class EvidenceLogger:
    def __init__(self, path: str | Path, run_id: str, node_id: str, *, boot_id=None) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.run_id, self.node_id = run_id, node_id
        self.boot_id, self.sequence = boot_id, 0
        self.stream_id = uuid4().hex
        self._lock = threading.Lock()

    def write(self, event: str, monotonic_ms: float, **fields: Any) -> None:
        record = {
            "schema": 1, "run_id": self.run_id, "node_id": self.node_id,
            "event": event, "utc": datetime.now(timezone.utc).isoformat(),
            "monotonic_ms": round(float(monotonic_ms), 3), **fields,
        }
        with self._lock, self.path.open("a", encoding="utf-8") as stream:
            record["sequence"] = self.sequence
            record["stream_id"] = self.stream_id
            if self.boot_id is not None:
                record["boot_id"] = self.boot_id
            stream.write(json.dumps(record, separators=(",", ":"), allow_nan=False) + "\n")
            self.sequence += 1


def log_checksum(entries: list) -> str:
    serial = [[int(entry.term), entry.value] for entry in entries]
    return hashlib.sha256(json.dumps(serial, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()
