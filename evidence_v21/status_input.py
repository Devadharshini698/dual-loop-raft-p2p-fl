"""Read a single published atomic snapshot without blocking a Windows rename."""
import json
import os
import sys


def _open_snapshot(name, flags):
    import ctypes
    from ctypes import wintypes as w
    import msvcrt

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
    kernel.CreateFileW.restype = w.HANDLE
    kernel.CloseHandle.argtypes = [w.HANDLE]
    # GENERIC_READ, share READ | WRITE | DELETE, OPEN_EXISTING. No delete access requested.
    handle = kernel.CreateFileW(name, 0x80000000, 1 | 2 | 4, None, 3, 0x80, None)
    if handle == w.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY | os.O_NOINHERIT)
    except BaseException:
        kernel.CloseHandle(handle)
        raise


def read_status(path, node, config, journal):
    opener = _open_snapshot if os.name == "nt" else None
    try:
        with open(path, "r", encoding="utf-8", opener=opener) as stream:
            return json.load(stream)
    except (OSError, json.JSONDecodeError) as error:
        # Preserve the old unavailable view. No cache, retry, peer substitution or new vote.
        fields = dict(client=node, error_type=type(error).__name__,
                      errno=getattr(error, "errno", None), winerror=getattr(error, "winerror", None),
                      json_position=getattr(error, "pos", None))
        rid = config.get("receipt_round")
        journal.LOCAL = config.get("evidence_local")
        journal.emit("STATUS_READ_FAILED", rid, **fields)
        print("STATUS_READ_FAILED", rid, json.dumps(fields), file=sys.stderr, flush=True)
        return {}

