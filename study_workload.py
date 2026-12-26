"""Replay measured outage durations against successive FL round deadlines."""
import json
import tarfile
from functools import lru_cache
import time
import tracemalloc
from pathlib import Path

import numpy as np

from src.fl.p2p_fl_task import P2PFLTask, PeerFlowerClient, make_non_iid_shards
from src.ml.fast_loop import FastLoopNodeEngine
from src.matched_metrics import share


@lru_cache(maxsize=1)
def image_sample(path):
    """Use a fixed disjoint pilot split within the first training batch."""
    with tarfile.open(path, 'r|gz') as archive:
        for member in archive:
            if member.name == 'cifar-10-batches-bin/data_batch_1.bin' and member.isfile():
                raw = archive.extractfile(member).read(4000*3073)
                break
        else:
            raise ValueError('CIFAR-10 binary training batch missing')
    data = np.frombuffer(raw, dtype=np.uint8).reshape(4000,3073)
    if data[:,0].max() >= 10:
        raise ValueError('invalid CIFAR class')
    x = data[:, 1:].reshape(-1, 3, 8, 4, 8, 4).mean(axis=(3, 5))
    return (x.reshape(len(x), -1)-127.5)/255, data[:, 0].astype(int)


def images(path, seed):
    features, labels = image_sample(path)
    x, y = features[:3200], labels[:3200]
    rng = np.random.default_rng(seed)
    owners = np.where(rng.random(len(y)) < .65, y%4, rng.integers(4, size=len(y)))
    clients = {str(i): PeerFlowerClient(x[owners == i], y[owners == i], 10) for i in range(4)}
    for i, client in enumerate(clients.values()):
        client.holdouts['test'] = (features[3600+i::4], labels[3600+i::4])
    return clients, (features[3200:3600], labels[3200:3600])


def continuity(rows, seed, version, period, cifar=None):
    data = images(cifar, seed) if cifar else make_non_iid_shards(seed=seed)
    task = P2PFLTask(*data, round_duration_ms=period)
    replay = [r for r in rows if r["seed"] == seed and r["version"] == version]
    if version != "Uninterrupted" and len(replay) != 4:
        raise ValueError("four matched interruptions required")
    delays = [0.] * 8
    for i, row in enumerate(replay):
        # Only delay beyond the modelled work-ready instant blocks aggregation.
        completion = row["completion_ms"]
        delays[i+2] = period if completion is None else max(0, completion-row.get("ready_ms", 60+row["training_ms"]))
    curve, lost, stalled = [], 0, 0.
    for delay in delays:
        stalled += min(period, delay)
        if delay >= period:
            lost += 1
            task.virtual_time_ms += period
        else:
            task.run_round()
        curve.append(task.accuracy())
    target = next(((i+1)*period for i, a in enumerate(curve)
                   if a >= .8 and delays[i] < period), None)
    return dict(seed=seed, version=version, period=period, lost=lost, curve=curve,
                stall_ms=stalled, stall_percent=100*stalled/(8*period),
                availability=1-stalled/(8*period), final=task.test_accuracy(), target_ms=target)


def profile(count, enabled, seed):
    clients, test = make_non_iid_shards(num_peers=count, seed=seed)
    task = P2PFLTask(clients, test)
    tracemalloc.start()
    start = time.process_time_ns()
    engines = [FastLoopNodeEngine() for _ in clients] if enabled else []
    encoded = 0
    app_bytes = 0
    for i in range(10):
        app_bytes += count*len(json.dumps([x.tolist() for x in task.parameters]).encode())
        for client in clients:
            update = task.receipts.prepare(client)
            app_bytes += len(json.dumps(update).encode())
            task.receipts.apply(update)
        for engine in engines:
            engine.train(np.full(10, (i+1)/10), i%3)
        if enabled and i == 9:
            for engine in engines:
                encoded += payload(engine.classifier.get_encoder_weights())
            encoded += count*payload(share(engines))
    cpu_ms = (time.process_time_ns()-start)/1e6
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return dict(clients=count, enabled=enabled, cpu_ms=cpu_ms, peak_python_bytes=peak,
                fl_bytes=app_bytes, encoder_bytes=encoded, seed=seed)


def payload(weights):
    return len(json.dumps({key: value.tolist() for key,value in weights.items()}).encode())

