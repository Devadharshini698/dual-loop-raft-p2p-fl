"""Single-host real-UDP load trial; graceful leader stop, not OS process kill."""
import argparse
from experiment_artifacts import provenance, sidecar
import csv
import json
import threading
import time
import uuid
from pathlib import Path
import numpy as np
from src.core.raft_node import Role
from .config import LabConfig, NodeSpec
from .demo import reserve_udp_ports, _wait_for_leader
from .runtime import PhysicalNodeRuntime


def on_clock(runtime, action, timeout=5):
    done, result = threading.Event(), []
    def callback():
        try:
            result.append((True, action(runtime.node)))
        except Exception as error:
            result.append((False, error))
        finally:
            done.set()
    runtime.clock.call_later(0, callback)
    if not done.wait(timeout):
        raise TimeoutError('scheduler response timed out')
    success, value = result[0]
    if not success:
        raise value
    return value


def commit_one(active, value, timeout=3):
    start = time.perf_counter()
    leader = _wait_for_leader(active, timeout)
    index = on_clock(leader, lambda node: node.propose(value))
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        committed = on_clock(leader, lambda node: node.commit_index >= index
                             and node.log[index].value == value and node.role is Role.LEADER)
        if committed:
            return (time.perf_counter() - start) * 1000, index
        time.sleep(0.005)
    raise TimeoutError('proposal did not commit within timeout')


def make_cluster(root):
    run_id = 'load-' + uuid.uuid4().hex[:12]
    specs = tuple(NodeSpec(f'node{i}', '127.0.0.1', port, i - 1, 'lo')
                  for i, port in enumerate(reserve_udp_ports(3), 1))
    config = LabConfig(run_id, specs, 100, str(root / run_id / 'state'), str(root))
    runtimes = []
    try:
        for i, spec in enumerate(specs):
            runtime = PhysicalNodeRuntime(config, spec.node_id, run_id, 100 + i)
            runtimes.append(runtime)
            runtime.start()
        return config, runtimes
    except Exception:
        for runtime in runtimes:
            runtime.close()
        raise


def exercise(config, runtimes, duration, rate, payload_bytes):
    active, rows, committed = list(runtimes), [], {}
    start, stopped, recovery_ms = time.monotonic(), None, None
    while time.monotonic() - start < duration:
        tick = time.monotonic()
        if stopped is None and tick - start >= duration / 2:
            stopped = _wait_for_leader(active, 3)
            crash_at = time.perf_counter()
            active.remove(stopped)
            stopped.close()
            _wait_for_leader(active, 5)
            recovery_ms = (time.perf_counter() - crash_at) * 1000
        value = dict(sequence=len(rows), payload='x' * payload_bytes)
        try:
            latency, index = commit_one(active, value)
            if index in committed and committed[index] != value:
                raise AssertionError('previously acknowledged log index was overwritten')
            committed[index] = value
            rows.append(dict(sequence=len(rows), latency_ms=latency, outcome='committed'))
        except (TimeoutError, RuntimeError) as error:
            rows.append(dict(sequence=len(rows), latency_ms='', outcome=type(error).__name__))
        time.sleep(max(0, 1 / rate - (time.monotonic() - tick)))
    if stopped is not None:
        restarted = PhysicalNodeRuntime(config, stopped.spec.node_id, config.cluster_id, 999)
        runtimes.append(restarted)
        active.append(restarted)
        restarted.start()
    commit_one(active, {'type': 'final-barrier'})
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        if all(on_clock(r, lambda n: all(n.commit_index >= i and n.log[i].value == v
                                        for i, v in committed.items())) for r in active):
            return rows, recovery_ms, True
        time.sleep(.05)
    return rows, recovery_ms, False


def run_trial(root, duration=15, rate=10, payload_bytes=256):
    if duration < 2 or not 0 < rate <= 100 or not 0 <= payload_bytes <= 16000:
        raise ValueError('duration >=2, rate in (0,100], payload bytes in [0,16000] required')
    root = Path(root).resolve()
    config, runtimes = make_cluster(root)
    started = time.perf_counter()
    try:
        rows, recovery, consistent = exercise(config, runtimes, duration, rate, payload_bytes)
        values = [row['latency_ms'] for row in rows if row['outcome'] == 'committed']
        report = dict(mode='single_host_real_udp', fault='graceful_leader_runtime_stop',
                      multi_machine=False, encrypted=any(r.network.security for r in runtimes),
                      duration_s=time.perf_counter() - started, attempted=len(rows),
                      committed=len(values), errors=len(rows) - len(values),
                      committed_prefix_preserved=consistent, leader_recovery_ms=recovery,
                      p50_ms=float(np.percentile(values, 50)) if values else None,
                      p95_ms=float(np.percentile(values, 95)) if values else None,
                      p99_ms=float(np.percentile(values, 99)) if values else None)
        folder = root / config.cluster_id
        with (folder / 'latencies.csv').open('w', newline='', encoding='utf-8') as handle:
            writer = csv.DictWriter(handle, fieldnames=['sequence', 'latency_ms', 'outcome'])
            writer.writeheader()
            writer.writerows(rows)
        (folder / 'summary.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
        meta = provenance("udp_load", [100,101,102], dict(duration=duration, rate=rate,
                          payload_bytes=payload_bytes, cluster=config.cluster_id),
                          "Local UDP peers", "Wall-clock commit latency and graceful leader stop")
        for name in ("latencies.csv","summary.json"):
            sidecar(folder/name,meta)
        return folder, report
    finally:
        for runtime in runtimes:
            runtime.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--duration', type=float, default=15)
    parser.add_argument('--rate', type=float, default=10)
    parser.add_argument('--payload-bytes', type=int, default=256)
    parser.add_argument('--output', default='results/load-trials')
    args = parser.parse_args()
    folder, report = run_trial(args.output, args.duration, args.rate, args.payload_bytes)
    print(folder)
    print(json.dumps(report, indent=2))
    if report['errors'] or not report['committed_prefix_preserved']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
