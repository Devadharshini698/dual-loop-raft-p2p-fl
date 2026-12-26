"""Run independent metrics without overwriting the legacy RQ fixtures."""
import argparse
import json
from pathlib import Path

import numpy as np

from src.fault_stream import SCENARIOS, stream
from src.matched_metrics import scores, fault_metrics, transfer
from src.witness_study import paired_trials
from src.stable_study import stable_study
from src.fl.p2p_fl_task import flower_runtime_status
from study_workload import continuity, profile

from experiment_artifacts import study_metadata, sidecar
from uuid import uuid4

ROOT = Path(__file__).resolve().parent / 'results' / 'experiments' / 'matched' / uuid4().hex


def interval(values):
    if not len(values):
        return None
    if len(values) < 10:
        return [float(np.mean(values)), None, None]
    rng = np.random.default_rng(42)
    means = rng.choice(values, (2000, len(values))).mean(axis=1)
    return [float(np.mean(values)), *np.percentile(means, [2.5,97.5]).tolist()]


def classification(rows, name):
    group = [r for r in rows if r['version'] == name]
    actual = [int(r['fault']=='crash') for r in group]
    predictions = [('link','crash','healthy_slow').index(r['prediction']) for r in group]
    result = scores(actual, predictions, classes=2)
    link = [r for r in group if r['fault']=='link']
    result.update(name=name, trials=len(group), acted=sum(r['decision']!='fallback' for r in group),
                  schedule="fixed_initial_leader",
                  completed=sum(r['completion_ms'] is not None for r in group),
                  caught=[sum(r['decision']=='likely_'+f and r['fault']==f for r in group)
                          for f in ('link','crash')],
                  attempts=sum(r['elections_during_fault'] for r in link),
                  handovers=sum(r['spurious_handovers'] for r in link),
                  duplicates=sum(r['duplicate_updates_applied'] for r in group if r['duplicate_updates_applied'] is not None),
                  incomplete=sum(r['completion_ms'] is None for r in group),
                  recovery=interval([r['completion_ms'] for r in group if r['completion_ms'] is not None]))
    return result


def paired(rows, seeds):
    results = {}
    for metric in ('elections_during_fault','spurious_handovers','completion_ms','correct'):
        delta = []
        for seed in seeds:
            values = []
            for version in ('Original','Recheck'):
                group = [r for r in rows if r['seed']==seed and r['version']==version
                         and (metric in ('completion_ms','correct') or r['fault']=='link')]
                numbers = [int(r['decision']=='likely_'+r['fault']) if metric=='correct'
                           else r[metric] for r in group]
                if len(numbers) == (4 if metric in ('completion_ms', 'correct') else 2) and None not in numbers:
                    values.append(float(np.mean(numbers)))
            if len(values)==2:
                delta.append(values[1]-values[0])
        results[metric] = interval(delta)
        results[metric+'_pairs'] = len(delta)
        results[metric+'_missing'] = len(seeds) - len(delta)
    return results


def summarize_faults(rows):
    output = {}
    for scenario in SCENARIOS:
        group = [r for r in rows if r['scenario']==scenario]
        entry = {k:sum(r[k] for r in group) for k in ('episodes','resolved','errors','pending','unresolved')}
        entry['resolution_ms'] = average([v for r in group for v in r['resolution_ms']])
        entry['schedule'] = 'fixed'
        entry['methods'] = {}
        for name in group[0]['detectors']:
            items = [r['detectors'][name] for r in group]
            healthy = sum(r['healthy_ms'] for r in items)
            rec = [r['recovery_samples'] for r in items if r['recovery_samples'] is not None]
            means = {k:average([v for r in items for v in r[k]])
                     for k in ('detection_ms','mistake_duration_ms','recurrence_ms')}
            entry['methods'][name] = dict(**means,recovery=interval(rec),recovered=len(rec),
                misses=sum(r['missed_crashes'] for r in items),
                censored=sum(r['censored_mistakes'] for r in items),
                rate=3600000*sum(r['mistakes'] for r in items)/healthy if healthy else None)
        output[scenario] = entry
    return output


def average(values):
    return float(np.mean(values)) if values else None


def grouped(rows, key, metrics):
    return {name:{metric:interval([r[metric] for r in rows if r[key]==name and r[metric]!=None])
                  for metric in metrics} for name in dict.fromkeys(r[key] for r in rows)}


def save(name, data):
    path = ROOT/name
    path.parent.mkdir(parents=True, exist_ok=True)
    source = "Seeded simulation and synthetic workloads"
    if name.startswith(('native_', 'flower_', 'independent_encoder', 'integrated_alarm', 'confidence_alarm',
                        'compound_alarm', 'adaptive_contact', 'refined_contact')):
        source = "Local socket or SQLite measurements with synthetic workloads. Control faults are simulated where applicable."
    metadata = study_metadata(name, data, source)
    if name == 'summary.json':
        metadata['configuration']['partition_seeds'] = list(range(72000,72030))
        metadata['configuration']['previous_seeds'] = list(range(100,100+len(data['seeds'])))
        metadata['configuration']['inputs'] = sorted(p.name for p in ROOT.glob('*.json') if 'provenance' not in p.name)
    with path.open('x', encoding='utf8') as out:
        json.dump(data, out, allow_nan=False)
    sidecar(path, metadata)
    print(path, flush=True)


def workload(rows, seeds, cifar):
    summary = {}
    for period in (250,1000):
        data = [continuity(rows, seed, name, period, cifar) for seed in seeds
                for name in ('Uninterrupted','Original','Recheck')]
        save(('images' if cifar else 'synthetic')+str(period)+'.json',data)
        stats = grouped(data,'version',['lost','stall_percent','availability','final','target_ms'])
        for name, values in stats.items():
            group = [r for r in data if r['version']==name]
            values['curve'] = np.mean([r['curve'] for r in group],axis=0).tolist()
            values['reached'] = sum(r['target_ms'] is not None for r in group)
        summary[period] = stats
    return summary


def run(seeds, images=None):
    ROOT.mkdir(parents=True,exist_ok=False)
    summary = dict(seeds=list(seeds),backend=flower_runtime_status()['backend'])
    for cohort, cohort_seeds in [('previous',range(100,100+len(seeds))),('heldout',seeds)]:
        rows = list(paired_trials(cohort_seeds))
        save(cohort+'.json',rows)
        summary[cohort] = [classification(rows,name) for name in ('Original','Recheck')]
        summary[cohort+'_effects'] = paired(rows,cohort_seeds)
        print(cohort,summary[cohort],flush=True)
    add_detectors(summary, seeds)
    transfers = [transfer(seed, mode) for seed in seeds
                 for mode in ('Fast only','Slow only','Combined')]
    save('transfer.json',transfers)
    summary['transfer'] = grouped(transfers,'mode',['recall','new','new_15','restart','restart_15'])
    summary['synthetic'] = workload(rows,seeds,None)
    if images:
        summary['images'] = workload(rows, seeds, images)
    profiles = [profile(n, enabled, seed) for n in (5,10,20,30,40,50)
                for seed in seeds for enabled in ((True,False) if seed%2 else (False,True))]
    save('profiles.json',profiles)
    summary['resources'] = resources(profiles)
    from run_rare_study import run as run_rare
    run_rare(summary, save, interval)
    from run_partition_study import run as run_partitions
    run_partitions(summary, save)
    save('summary.json',summary)


def add_detectors(summary, seeds):
    faults = [fault_metrics(seed, scenario, *stream(seed, scenario))
              for seed in seeds for scenario in SCENARIOS]
    save('faults.json',faults)
    summary['faults'] = summarize_faults(faults)
    summary['stable'] = stable_study(seeds)
    add_guarded(summary, seeds)


def add_guarded(summary, seeds):
    rows = [fault_metrics(seed, scenario, *stream(seed, scenario, guarded=True))
            for seed in seeds for scenario in SCENARIOS]
    save('guarded.json', rows)
    summary['guarded'] = summarize_faults(rows)


def resources(profiles):
    result = {}
    for n in sorted({r['clients'] for r in profiles}):
        groups = [[r for r in profiles if r['clients']==n and r['enabled']==status]
                  for status in (False,True)]
        pairs = list(zip(*groups,strict=True))
        result[n] = dict(cpu=interval([100*(b['cpu_ms']/a['cpu_ms']-1) for a,b in pairs]),
            memory=interval([(b['peak_python_bytes']-a['peak_python_bytes'])/1e6 for a,b in pairs]),
            traffic=interval([100*b['encoder_bytes']/a['fl_bytes'] for a,b in pairs]))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--images',type=Path,help='Include CIFAR-10 binary batches in a new run')
    parser.add_argument('--seeds', type=int, default=30, help='Number of held-out seeds')
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error('at least one seed is required')
    run(range(300,300+args.seeds), args.images)
