"""Compare adaptive alternate probing and retrospective restart confirmation."""
import json
from run_partition_study import configure, measure, CASES
from run_matched_study import ROOT, save
import sys
from src.fault_stream import stream
from src.matched_metrics import detector_series, intervals
from src.rare_guard import sustained_alarm
from src.partition_guard import checked_alarm, fused_alarm, adaptive_fused_alarm


def trial(seed, case, adaptive, fusion=False):
    paths = []
    def plan(net):
        probe = configure(net, seed, case)
        probe.adaptive = adaptive
        paths.append(probe)
        return probe
    samples, labels, _, states = stream(seed, 'custom', guarded=True, plan=plan)
    alarm = checked_alarm(samples, sustained_alarm(samples, detector_series(samples, labels, seed)['Online']))
    flags = list(alarm)
    if fusion == "adaptive":
        flags = list(adaptive_fused_alarm(samples, flags))
    elif fusion:
        flags = list(fused_alarm(samples, flags))
    truth = [state == 1 for state in states]
    metrics = measure(truth[40:], flags[40:])
    known = 0
    restarts = []
    for s in samples:
        boot = max(v for v in [s['direct_boot'], s['alternate_boot'], known] if v is not None)
        if boot > known:
            restarts.append(s['time'])
            known = boot
    episodes = intervals(truth)
    confirmed = sum(any(b*100 <= t < (episodes[i+1][0]*100 if i+1<len(episodes) else 16000)
                        for t in restarts) for i,(a,b) in enumerate(episodes) if b<len(samples))
    return dict(seed=seed, case=case, adaptive=adaptive, messages=len(paths[0].net.records),
                confirmed=confirmed, restart_reports=len(restarts), **metrics)


def run():
    fresh = "--fresh" in sys.argv
    seeds = range(73000,73030) if fresh else range(72000,72030)
    rows = [trial(seed,case,adaptive) for seed in seeds
            for case in CASES for adaptive in (False,True)]
    save('adaptive_probe_fresh.json' if fresh else 'adaptive_probe_trials.json',rows)
    for adaptive in (False,True):
        group = [r for r in rows if r['adaptive']==adaptive]
        print(adaptive, {k:sum(r[k] for r in group) for k in
              ('messages','confirmed','restart_reports','episodes','false_ms','misses')}, flush=True)
    return rows


if __name__=='__main__':
    run()
