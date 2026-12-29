"""Out-of-process, read-only Windows exit-code observation."""
import ctypes
from ctypes import wintypes as w
import json
import os
from pathlib import Path
import threading
import time


def watch(directory, done):
    kernel=ctypes.WinDLL("kernel32",use_last_error=True)
    kernel.OpenProcess.argtypes=[w.DWORD,w.BOOL,w.DWORD]
    kernel.OpenProcess.restype=w.HANDLE
    kernel.GetExitCodeProcess.argtypes=[w.HANDLE,ctypes.POINTER(w.DWORD)]
    kernel.CloseHandle.argtypes=[w.HANDLE]
    handles={}
    try:
        while not done.is_set():
            for path in directory.glob("*.jsonl"):
                if path not in handles:
                    pid=int(path.stem.split("-")[0])
                    handle=kernel.OpenProcess(0x1000,False,pid)
                    if handle:
                        handles[path]=handle
            for path,handle in handles.items():
                code=w.DWORD()
                if kernel.GetExitCodeProcess(handle,ctypes.byref(code)) and code.value==86:
                    with (directory/"exit.json").open("x") as out:
                        json.dump(dict(journal=path.name,exit=code.value,ns=time.monotonic_ns()),out)
                        out.flush()
                        os.fsync(out.fileno())
                    return
            done.wait(.005)
    finally:
        for handle in handles.values():
            kernel.CloseHandle(handle)


def observe():
    done=threading.Event()
    directory=Path(os.environ["EVIDENCE_V2_PATH"])
    worker=threading.Thread(target=watch,args=(directory,done),daemon=True)
    worker.start()
    return done

