"""Single-use Windows timing diagnostic. Never imports a trial launcher or qualifies a release."""
import ast
import cProfile
import ctypes as ct
from datetime import datetime, timezone
import gc
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import pstats
import subprocess
import sys
import threading
import time
from time import perf_counter

import numpy as np

from src.ml.fast_loop import SplitFailureClassifier

HERE = Path(__file__).parent
TEST = Path("tests/unit/test_fast_loop.py")
SOURCE = Path("src/ml/fast_loop.py")
KERNEL = ct.WinDLL("kernel32", use_last_error=True)
KERNEL.GetCurrentThread.restype = ct.c_void_p
KERNEL.QueryThreadCycleTime.argtypes = (ct.c_void_p, ct.POINTER(ct.c_ulonglong))


def timed(model, samples):
    started = perf_counter()
    for index, x in enumerate(samples):
        model.predict_proba(x)
        model.partial_fit(x, index % 3, 1.0)
    elapsed = perf_counter() - started
    return elapsed


def check_loop():
    def definition(path, name):
        return next(n for n in ast.parse(path.read_bytes()).body if getattr(n, "name", "") == name)
    original = definition(TEST, "test_micro_overhead_benchmark").body
    local = definition(Path(__file__), "timed").body
    if list(map(ast.dump, original[3:-1])) != list(map(ast.dump, local[:-1])):
        raise RuntimeError("timed code differs from test")


def snapshot():
    idle, kernel, user, cycles = (ct.c_ulonglong() for _ in range(4))
    if not KERNEL.GetSystemTimes(ct.byref(idle), ct.byref(kernel), ct.byref(user)):
        raise ct.WinError(ct.get_last_error())
    if not KERNEL.QueryThreadCycleTime(KERNEL.GetCurrentThread(), ct.byref(cycles)):
        raise ct.WinError(ct.get_last_error())
    return (idle.value, kernel.value + user.value, cycles.value,
            time.thread_time_ns(), time.process_time_ns())


def batch(condition, pos):
    events = []
    def observe(phase, info):
        events.append((phase, info["generation"], time.perf_counter_ns()))
    t0 = perf_counter()
    model = SplitFailureClassifier(seed=21)
    rng = np.random.default_rng(22)
    samples = rng.random((1_000, 10))
    setup = perf_counter() - t0
    profiler = cProfile.Profile() if condition == "profile" else None
    gc.callbacks.append(observe)
    try:
        before = snapshot()
        if profiler:
            profiler.enable()
        seconds = timed(model, samples)
        if profiler:
            profiler.disable()
        after = snapshot()
    finally:
        gc.callbacks.remove(observe)
    idle, total, cycles, thread, process = (b-a for a, b in zip(before, after))
    data = dict(condition=condition, pid=os.getpid(), position=pos, setup_ms=setup*1000,
                wall_ms=seconds*1000, below_100ms=seconds < 0.100, thread_ms=thread/1e6,
                process_ms=process/1e6, thread_cycles=cycles, gc_events=events,
                system_busy_pct=100*(1-idle/total) if total else None,
                model_sha256=sha256(model._weights.tobytes()+model._biases.tobytes()).hexdigest())
    if profiler:
        stats = pstats.Stats(profiler).stats
        data["profile"] = [dict(function=k[2], calls=v[1], self_ms=v[2]*1000, cumulative_ms=v[3]*1000)
                           for k, v in sorted(stats.items(), key=lambda item: -item[1][2])[:14]]
    return data


def concurrent(pos):
    ready, done = threading.Event(), threading.Event()
    def competing_thread():
        limit = perf_counter() + 1
        ready.set()
        while not done.is_set() and perf_counter() < limit:
            pass
    worker = threading.Thread(target=competing_thread)
    worker.start()
    ready.wait()
    try:
        return batch("contended", pos)
    finally:
        done.set()
        worker.join()


def main():
    check_loop()
    if len(sys.argv) == 2:
        mode = sys.argv[1]
        for i in range(1, {"ambient": 5, "contended": 3, "profile": 1}[mode]+1):
            row = concurrent(i) if mode == "contended" else batch(mode, i)
            print(json.dumps(row), flush=True)
        return
    paths = [HERE/"PLAN.md", Path(__file__), TEST, SOURCE, Path("work/x33")/SOURCE]
    metadata = dict(utc=datetime.now(timezone.utc).isoformat(), python=platform.python_version(),
                    numpy=np.__version__, os=platform.platform(), logical_cpus=os.cpu_count(),
                    gc_enabled=gc.isenabled(), switch_interval=sys.getswitchinterval(),
                    hashes={p.name if p.parent == HERE else p.as_posix(): sha256(p.read_bytes()).hexdigest()
                            for p in paths})
    with (HERE/"observations.jsonl").open("x", encoding="utf8") as f:
        print(json.dumps(metadata), file=f, flush=True)
        for mode in ("ambient", "ambient", "ambient", "contended", "profile"):
            proc = subprocess.run([sys.executable, "-B", "-m", "mr33_perf.diagnose", mode],
                                  text=True, capture_output=True, timeout=60)
            f.write(proc.stdout)
            print(json.dumps(dict(mode=mode, exit=proc.returncode, stderr=proc.stderr)), file=f, flush=True)
            print(proc.stdout, proc.stderr, flush=True)
            proc.check_returncode()


if __name__ == "__main__":
    main()
