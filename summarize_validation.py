"""Read-only matched native validation report, including failed attempts."""
from collections import Counter
from datetime import datetime
import base64
import json
from pathlib import Path
import statistics
import sys
import numpy as np
from summarize_native_profile import summarize
from verify_loopback_recovery import verify, require
from validation_encoder import fixture
from src.ml.compact_encoder import unpack, unpack_exact
from src.ml.fast_loop import SplitFailureClassifier


def encoder(root):
    state = json.loads((root/'state/node1.json').read_text())
    entries = [v for _, v in state['log'][:state['commit_index']+1]
               if v.get('type') == 'validation_encoder']
    require(len(entries) == 1, 'expected one committed encoder')
    mode = entries[0]['format']
    require(entries[0] == fixture(mode), 'different encoder')
    data = base64.b64decode(entries[0]['data'])
    source = SplitFailureClassifier(seed=42).get_encoder_weights()
    if mode == 'original':
        restored = {}
        offset = 0
        for key, value in source.items():
            restored[key] = np.frombuffer(data, '<f8', value.size, offset).reshape(value.shape)
            offset += value.size*8
    else:
        restored = (unpack_exact if mode == 'lossless' else unpack)(data)
    error = max(float(np.max(abs(v-restored[k]))) for k,v in source.items())
    require(mode == 'int16' or error == 0, 'non-exact encoder')
    return dict(mode=mode, bytes=len(data), max_error=error)


def measurements(root, phase, events):
    name = phase+'-interval.json'
    start,end = json.loads((root/name).read_text())
    counts, sizes = Counter(), Counter()
    for event in events:
        if event['event'] == 'udp_sent' and start <= datetime.fromisoformat(event['utc']).timestamp() <= end:
            counts[event['kind']] += 1
            sizes[event['kind']] += event['size']
    result = summarize(root, name)
    result.update(udp_by_kind=sizes, packets=counts, udp_bytes=sum(sizes.values()))
    return result


def collect(root):
    report = json.loads((root/'matched_resume_evidence.json').read_text())
    events = [json.loads(line) for p in (root/'runs/demo').glob('node*.jsonl')
              for line in p.read_text().splitlines()]
    outage = json.loads((root/'outage.json').read_text())
    faults = report['raft_faults']
    encoded = encoder(root)
    start = json.loads((root/'healthy-interval.json').read_text())[0]
    startup = [e for e in events if e['event']=='udp_sent' and
               datetime.fromisoformat(e['utc']).timestamp()<start]
    # The fixture is the only application entry before the healthy job starts.
    # Only a heartbeat carrying that entry can exceed the base64 payload size.
    minimum = 4*((encoded['bytes']+2)//3)
    sends = [e['size'] for e in startup if e['kind']=='HEARTBEAT' and e['size']>=minimum]
    require(bool(sends), 'no encoder-bearing datagrams observed')
    encoded.update(datagram_sizes=sends, startup_udp=sum(e['size'] for e in startup))
    return dict(run=root.name, verified=verify(root), encoder=encoded,
                duration_ms=(outage['end']-outage['start'])//1000000,
                drops=sum(e['event']=='emulated_drop' for e in events),
                witnesses=sum(e['event']=='witness_reply' for e in events),
                recovery={k:v for k,v in faults.items() if k.endswith('_s')},
                **{phase:measurements(root,phase,events) for phase in ('healthy','interrupted')})


def report(roots):
    rows, failures = [], []
    for root in roots:
        try:
            rows.append(collect(root))
        except (ValueError, OSError, KeyError, IndexError) as exc:
            failures.append(dict(run=root.name, error=str(exc)))
    stats = {}
    for mode in ('original','lossless','int16'):
        group = [r for r in rows if r['encoder']['mode']==mode]
        if not group:
            continue
        stats[mode] = {}
        for phase in ('healthy','interrupted'):
            stats[mode][phase] = {}
            for key in ('wall_s','cpu','peak_sampled_rss','tcp','udp_bytes'):
                values = [r[phase][key] for r in group]
                stats[mode][phase][key] = dict(n=len(values),mean=statistics.mean(values),
                                                 low=min(values),high=max(values))
    return dict(runs=rows, failures=failures, descriptive=stats)


if __name__ == '__main__':
    result = report(map(Path,sys.argv[1:]))
    from experiment_artifacts import run_directory, provenance, sidecar
    path = run_directory("summaries") / "native_validation.json"
    path.write_text(json.dumps(result,indent=2), encoding="utf8")
    sidecar(path, provenance("native_validation", 42, {"inputs":sys.argv[1:]},
                "Retained local process logs", "Recomputed profile and recovery data from input directories"))
    print(path)
    print(len(result['runs']),result['failures'])
