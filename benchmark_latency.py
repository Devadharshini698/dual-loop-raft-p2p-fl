"""Local component latency, not distributed commit latency or throughput."""
import csv
from experiment_artifacts import run_directory, provenance, sidecar
import uuid
from pathlib import Path
from time import perf_counter_ns
import numpy as np
from physical_testbed.store import StableStateStore
from src.ml.fast_loop import SplitFailureClassifier


def measure(name, operation, count):
    timings = []
    for i in range(count):
        start = perf_counter_ns()
        operation(i)
        timings.append((perf_counter_ns() - start) / 1000)
    return dict(component=name, samples=count, p50_us=np.percentile(timings, 50),
                p95_us=np.percentile(timings, 95), p99_us=np.percentile(timings, 99))


def main():
    root = run_directory('latency')
    root.mkdir(exist_ok=True)
    path = root / f'latency-state-{uuid.uuid4().hex}.json'
    store = StableStateStore(path)
    model = SplitFailureClassifier()
    x = np.full(10, 0.5)
    store.save_raft(1, None, [], -1, 1)
    def old_path(_):
        # Emulate the previous implementation's unconditional disk write.
        store._last_durable = None
        store.save_raft(1, None, [], -1, 1)
    try:
        rows = [measure('unchanged_state_previous_unconditional_write', old_path, 200),
                measure('unchanged_state_deduplicated',
                        lambda _: store.save_raft(1, None, [], -1, 1), 200),
                measure('changed_state_durable_write',
                        lambda i: store.save_raft(i + 2, None, [], -1, 1), 200),
                measure('classifier_predict', lambda _: model.predict_proba(x), 1000)]
        with (root / 'local_latency.csv').open('x', newline='', encoding='utf-8') as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        sidecar(root / 'local_latency.csv', provenance("component_latency",42,
                {"samples": [200,200,200,1000], "features": 10}, "Local disk and constant input",
                "perf_counter_ns elapsed microseconds. Previous write behavior emulated by clearing cache."))
        print(root)
        for row in rows:
            print(row)
    finally:
        path.unlink(missing_ok=True)
        path.with_suffix('.json.tmp').unlink(missing_ok=True)


if __name__ == '__main__':
    main()
