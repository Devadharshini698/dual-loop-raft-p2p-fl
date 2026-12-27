"""Summarize every retained native arm without excluding failed attempts."""
import argparse
import csv
import json
from datetime import datetime
from pathlib import Path

from run_matched_policy_pilot import STUDY, learning_summary, load_protocol


def duration(attempt):
    return (datetime.fromisoformat(attempt['finished_utc']) -
            datetime.fromisoformat(attempt['started_utc'])).total_seconds()


def metadata(run):
    return json.loads((run / 'provenance.json').read_text())


def election_count(run):
    events = set()
    for path in (run / 'runs/demo').glob('node*.jsonl'):
        for line in path.read_text(encoding='utf8').splitlines():
            row = json.loads(line)
            if row['event'] == 'leader_elected':
                events.add((row['term'], row['node_id']))
    return len(events)


def warmup_timing(run, attempt):
    ledger = run / 'runs/demo/fault-events.jsonl'
    if not ledger.exists():
        return dict(startup_and_warmup_seconds=0, learning_window_seconds=0)
    events = [json.loads(line) for line in ledger.read_text(encoding='utf8').splitlines()]
    completed = next((r for r in events if r['event'] == 'learning_experiment_finished'), None)
    started = next((r for r in events if r['event'] in ('outage_started', 'process_killed')), None)
    if not completed:
        return dict(startup_and_warmup_seconds=None, learning_window_seconds=None)
    total = datetime.fromisoformat(completed['utc']).timestamp() - datetime.fromisoformat(
        attempt['started_utc']).timestamp()
    window = (completed['monotonic_ms'] - started['monotonic_ms']) / 1000 if started else None
    return dict(startup_and_warmup_seconds=total, learning_window_seconds=window)


def summarize(path, baseline=None):
    trial = json.loads(path.read_text(encoding='utf8'))
    row = dict(arm=trial['arm'], status=trial['status'], peer_seed=trial['peer_seed'],
               application_seed=trial['application_seed'], error=trial.get('error'),
               attempts=len(trial['attempts']), source_revision=None)
    if not trial['attempts'] or not trial['attempts'][-1]['run']:
        return row
    run = Path(trial['attempts'][-1]['run'])
    source = metadata(run)
    row['source_revision'] = source['git_commit']
    row['fault_duration_seconds'] = duration(trial['attempts'][-1])
    row['healthy_duration_seconds'] = duration(trial['attempts'][0])
    row['runtime_source_match'] = baseline is None or all(
        source['source_sha256'].get(name) == digest for name, digest in baseline.items())
    if trial['status'] != 'verified':
        return row
    evidence = json.loads((run / 'matched_resume_evidence.json').read_text())
    fault = evidence['raft_faults']
    learning = learning_summary(run)
    proof = trial['verification']['recovery']
    row.update(fault_delivered=proof['fault_delivered'],
               exact_model_match=proof['digest'] == trial['verification']['reference']['checkpoint_payload_sha256'],
               digest=proof['digest'], held_out_accuracy=proof['accuracy'],
               completed_rounds=proof['rounds'], unique_contributions_per_round=proof['clients_per_round'],
               committed_index=proof['committed_index'],
               fault_to_manifest_seconds=fault['commit_after_fault_s'],
               second_failover_seconds=fault['second_failover_s'],
               resubmission_seconds=fault['resume_submit_to_finish_s'],
               observed_elections=election_count(run), unnecessary_elections=None,
               **learning)
    row.update(warmup_timing(run, trial['attempts'][-1]))
    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--phase', choices=('development', 'evaluation'), default='development')
    parser.add_argument('--seed', type=int, default=42)
    args = parser.parse_args()
    config = load_protocol()
    allowed = config['development_seeds'] if args.phase == 'development' else config['evaluation_seeds']
    if args.seed not in allowed:
        parser.error('seed not predeclared for phase')
    directory = STUDY / 'runs' / args.phase / f'seed-{args.seed}'
    paths = [directory / arm / 'trial.json' for arm in config['arms']]
    base = next((metadata(Path(json.loads(p.read_text())['attempts'][-1]['run']))['source_sha256']
                 for p in paths if p.exists() and json.loads(p.read_text())['attempts'][-1]['run']), {})
    relevant = {k: v for k, v in base.items() if k.startswith(('src/', 'physical_testbed/', 'flowerapp/'))
                or k in ('run_loopback_flower_resume.py', 'loopback_scenario.py', 'experiment_artifacts.py')}
    rows = [summarize(p, relevant) for p in paths if p.exists()]
    output = directory / 'pilot_analysis_v3.json'
    if output.exists():
        parser.error(f'analysis already exists: {output}')
    output.write_text(json.dumps(dict(protocol=config, trials=rows), indent=2), encoding='utf8')
    with output.with_suffix('.csv').open('w', newline='', encoding='utf8') as file:
        fields = ('arm', 'status', 'fault_delivered', 'exact_model_match', 'fault_to_manifest_seconds',
                  'observed_elections', 'ready_predictions', 'applied_advice',
                  'recovery_phase_advice', 'sampled_peer_cpu_ms')
        writer = csv.DictWriter(file, fieldnames=fields, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)
    print(output)


if __name__ == '__main__':
    main()
