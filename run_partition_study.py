"""Paired stress tests. Ground truth is used only for evaluation."""
import json
import numpy as np
from src.core.types import FaultType, FaultEvent
from src.fault_stream import stream, schedule
from src.partition_guard import AlternateProbe, checked_alarm
from src.rare_guard import sustained_alarm
from src.matched_metrics import detector_series, detector_metrics, intervals
from run_matched_study import ROOT, save, interval

CASES = ('Variable partition','Lossy alternate path','All paths blocked',
         'Partition + witness outage','Crash during partition','Restart during partition',
         'Permanent crash','Crash + witness outage','Short restart')


def configure(net, seed, case):
    rng = np.random.default_rng(seed+90000)
    start = 4000
    end = start + (5000 if case=='Original 5 s' else int(rng.integers(36,106))*100)
    lossy = case == 'Lossy alternate path'
    probe = AlternateProbe(net.clock, seed+80000, float(rng.uniform(.03,.18)) if lossy else 0.)
    if case not in ('Permanent crash','Crash + witness outage','Short restart'):
        schedule(net,'leader_partition',start,end)
    if case=='All paths blocked':
        probe.net.add_fault(FaultEvent(start,end,FaultType.LINK_DROP,('observer','leader')))
    if 'witness outage' in case:
        net.add_fault(FaultEvent(start,start+int(rng.integers(12,40))*100,
                                 FaultType.NODE_CRASH,('a','b')))
    if case in ('Crash during partition','Restart during partition'):
        onset = start+int(rng.integers(5,30))*100
    elif case in ('Permanent crash','Crash + witness outage','Short restart'):
        onset = start
    else:
        return probe
    stop = onset+int(rng.integers(5,23))*100 if case=='Restart during partition' else 17000
    if case=='Short restart':
        stop = onset+int(rng.integers(5,23))*100
    for path in (net,probe.net):
        path.add_fault(FaultEvent(onset,stop,FaultType.NODE_CRASH,('leader',)))
    return probe


def measure(truth, flags):
    d = detector_metrics(truth, flags)
    return dict(episodes=d['mistakes'], false_ms=100*sum(a and not b for a,b in zip(flags,truth)),
                delays=d['detection_ms'], misses=d['missed_crashes'],
                active_at_crash=sum(flags[i-1] for i,_ in intervals(truth) if i))


def trial(seed, case):
    paths = []
    def plan(net):
        paths.append(configure(net,seed,case))
        return paths[0]
    samples, labels, _, states = stream(seed,'custom',guarded=True,plan=plan)
    raw = detector_series(samples,labels,seed)['Online']
    before = list(sustained_alarm(samples,raw))
    after = list(checked_alarm(samples,before))
    down = [state == 1 for state in states]
    valid = [x for x in labels if x.label >= 0]
    errors = sum(int(x.label)!=states[int(x.started_ms//100)] for x in valid)
    return dict(seed=seed,case=case,extra_messages=len(paths[0].net.records),
                resolved=len(valid),errors=errors,
                before=measure(down[40:],before[40:]),after=measure(down[40:],after[40:]))


def summarize(rows):
    result = dict(trials=len(rows),resolved=sum(r['resolved'] for r in rows),
                  errors=sum(r['errors'] for r in rows),
                  messages=sum(r['extra_messages'] for r in rows),
                  delta_ms=interval([r['after']['false_ms']-r['before']['false_ms'] for r in rows]))
    for method in ('before','after'):
        tests = [r[method] for r in rows]
        delays = [v for t in tests for v in t['delays']]
        result[method] = {k:sum(t[k] for t in tests)
                          for k in ('false_ms','episodes','misses','active_at_crash')}
        result[method].update(hits=len(delays),delay=float(np.mean(delays)) if delays else None)
    return result


def run(report, save_result=save):
    rows = []
    groups = {}
    for case in ('Original 5 s', *CASES):
        seeds = range(300,330) if case=='Original 5 s' else range(72000,72030)
        batch = [trial(seed,case) for seed in seeds]
        rows.extend(batch)
        groups[case] = summarize(batch)
        print(case,groups[case],flush=True)
    fresh = rows[30:]
    groups['Fresh total'] = summarize(fresh)
    groups['Fresh total']['delta_ms'] = interval([
        np.mean([r['after']['false_ms']-r['before']['false_ms'] for r in fresh if r['seed']==seed])
        for seed in seeds])
    save_result('partition_trials.json',rows)
    report['partitions'] = groups


if __name__=='__main__':
    report = {'seeds': list(range(300,330))}
    run(report)
    save('partition_study_summary.json',report)
