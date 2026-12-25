"""Optional Windows loopback profiling for the existing Flower probe."""
import ctypes
import json
import os
from pathlib import Path
import socket
import threading
import time

folder = os.environ.get("DUAL_LOOP_PROFILE")
if folder:
    stats = {"tcp": 0, "udp": 0}
    for method in ("send", "sendall", "sendto"):
        original = getattr(socket.socket, method)
        def measured(sock, data, *args, _original=original, _method=method, **kwargs):
            result = _original(sock, data, *args, **kwargs)
            if sock.family == socket.AF_INET:
                stats["udp" if _method == "sendto" else "tcp"] += (
                    len(data) if result is None else result)
            return result
        setattr(socket.socket, method, measured)

    def sample():
        kernel = ctypes.WinDLL("kernel32")
        psapi = ctypes.WinDLL("psapi")
        handle = ctypes.c_void_p(-1)
        data = (ctypes.c_size_t * 12)()
        data[0] = ctypes.sizeof(data)
        path = Path(folder) / f"{os.getpid()}.jsonl"
        with path.open("a", encoding="utf8") as stream:
            while True:
                if psapi.GetProcessMemoryInfo(handle, ctypes.byref(data), ctypes.sizeof(data)):
                    stream.write(json.dumps(dict(ts=time.time(), cpu=time.process_time(),
                                      rss=data[2], **stats))+"\n")
                    stream.flush()
                time.sleep(.25)

    threading.Thread(target=sample, daemon=True).start()
