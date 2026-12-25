"""Run paired simulated crash studies against the existing confirmed-label cohort."""
import json
import numpy as np
from src.rare_guard import RareGuard, sustained_alarm
from src.matched_metrics import detector_series, detector_metrics, transfer
from src.fault_stream import stream, SCENARIOS
from src.witness_study import TrainingTrial, EvidenceTrial, Trace
from src.ml.fast_loop import SplitFailureClassifier


def election_rows(seeds):
    model = SplitFailureClassifier(seed=17, default_lr=.1)
    guard = RareGuard(model)
    examples = []
    for seed in range(60):
        label = int(seed % 20 == 0)
        trace = Trace.generate(seed, 'crash' if label else 'link', False)
        trial = TrainingTrial(trace, 'current_gate', model)
        trial.interrupt()
        for x in trial.training_vectors():
            examples.append((x, label))
            guard.observe(x, label)
    for _ in range(30):
        for x, label in examples:
            model.partial_fit(x, label, 1.)
    for seed in seeds:
        for fault in ('link','crash'):
            for early in (True, False):
                trace = Trace.generate(seed, fault, early)
                for method, predictor in [('Baseline',model),('Enhanced',guard)]:
                    row = EvidenceTrial(trace,'current_gate',predictor).run()
                    yield dict(method=method, **row)


def detect(seed, name):
    samples, labels, pending = stream(seed, name, guarded=True)
    baseline = detector_series(samples, labels, seed)['Online']
    enhanced = list(sustained_alarm(samples, baseline))
    truth = [s['down'] for s in samples]
    valid = [x for x in labels if x.label >= 0]
    errors = sum(int(x.label) != truth[int(x.started_ms//100)] for x in valid)
    return dict(seed=seed, scenario=name, resolved=len(valid), errors=errors,
                episodes=len(labels)+pending,
                Baseline=detector_metrics(truth[40:],baseline[40:]),
                Enhanced=detector_metrics(truth[40:],enhanced[40:]))


def summarize(method, rare, alarms, votes, interval):
    rows = [r for r in rare if r['method']==method]
    matrix = np.sum([r['matrix'] for r in rows],axis=0)
    permanent = [r[method] for r in alarms if r['scenario']=='crash']
    links = [r for r in votes if r['method']==method and r['fault']=='link']
    crashes = [r for r in votes if r['method']==method and r['fault']=='crash']
    delays = [v for r in permanent for v in r['detection_ms']]
    return dict(recall=interval([r['recall'] for r in rows]), matrix=matrix.tolist(),
                rare_total=int(matrix[1].sum()), rare_hits=int(matrix[1,1]),
                threshold_hits=sum(r['actions'] for r in rows),
                false_calls=sum(r['false_actions'] for r in rows),
                permanent=len(delays), total=len(permanent), mean_ms=float(np.mean(delays)) if delays else None,
                mistakes=sum(r[method]['mistakes'] for r in alarms),
                false_ms=sum(sum(r[method]['mistake_duration_ms']) for r in alarms),
                elections=sum(r['election_starts'] for r in links),
                handovers=sum(r['spurious_handovers'] for r in links),
                link_trials=len(links), crash_trials=len(crashes),
                crash_actions=sum(r['decision']=='likely_crash' for r in crashes),
                label_errors=sum(r['errors'] for r in alarms), resolved=sum(r['resolved'] for r in alarms))


def stress(summary, save):
    rows = [detect(s,'extended_partition') for s in summary['seeds']]
    save('rare_stress.json', rows)
    for method, item in summary['rare'].items():
        item['stress_false_ms'] = sum(sum(r[method]['mistake_duration_ms']) for r in rows)
        item['stress_mistakes'] = sum(r[method]['mistakes'] for r in rows)


def run(summary, save, interval):
    seeds = summary['seeds']
    rare = [dict(method=m, **transfer(s,mode)) for s in seeds
            for m,mode in [('Baseline','Audit'),('Enhanced','Prototype')]]
    save('rare_transfer.json', rare)
    votes = list(election_rows(seeds))
    save('rare_votes.json', votes)
    alarms = [detect(s,n) for s in seeds for n in SCENARIOS]
    save('rare_detection.json', alarms)
    summary['rare'] = {m:summarize(m,rare,alarms,votes,interval) for m in ('Baseline','Enhanced')}
    stress(summary, save)
    print(summary['rare'])


if __name__ == '__main__':
    from run_matched_study import ROOT, save, interval
    report = json.loads((ROOT/'summary.json').read_text())
    run(report,save,interval)
    save('summary.json',report)
