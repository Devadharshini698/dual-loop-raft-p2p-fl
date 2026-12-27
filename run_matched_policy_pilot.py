"""Run a predeclared, single-host four-policy native recovery pilot."""
import argparse
import csv
import json
import platform
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parent
STUDY = ROOT / 'results/experiments/native_validation/matched-policy-9.8c'


def load_protocol(path=STUDY / 'protocol.json'):
    data = json.loads(path.read_text(encoding='utf8'))
    if set(data['arms']) != {'standard', 'witness', 'local', 'dual'}:
        raise ValueError('four predeclared arms required')
    if set(data['development_seeds']) & set(data['evaluation_seeds']):
        raise ValueError('development and evaluation seeds overlap')
    return data


def trial_command(protocol, arm, seed, kind, port, options_path):
    settings = protocol['arms'][arm]
    command = [sys.executable, str(ROOT / 'run_loopback_flower_resume.py'),
               '--raft-manifests', '--recovery-policy', settings['recovery_policy'],
               '--peer-seed', str(seed), '--application-seed',
               str(seed + protocol['application_seed_offset']), '--port', str(port)]
    if settings['learn_cycles']:
        command += ['--learn-cycles', str(settings['learn_cycles']),
                    '--learning-options', str(options_path)]
    command.append('--healthy-only' if kind == 'healthy' else '--raft-faults')
    return command


def run_command(command, folder, timeout):
    started = datetime.now(timezone.utc).isoformat()
    try:
        completed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True,
                                   timeout=timeout, check=False)
        output, code = completed.stdout + completed.stderr, completed.returncode
    except subprocess.TimeoutExpired as error:
        output = (error.stdout or b'').decode('utf8', 'replace') if isinstance(error.stdout, bytes) else error.stdout or ''
        output += '\nTIMEOUT: ' + str(error)
        code = -1
    (folder / 'controller.log').write_text(output, encoding='utf8')
    first = output.splitlines()[0] if output.splitlines() else ''
    run = Path(first) if first else None
    return dict(command=command, started_utc=started,
                finished_utc=datetime.now(timezone.utc).isoformat(), exit_code=code,
                run=str(run) if run and run.is_dir() else None)


def event_rows(run):
    for path in sorted((run / 'runs/demo').glob('node*.jsonl')):
        for line in path.read_text(encoding='utf8').splitlines():
            yield json.loads(line)


def learning_summary(run):
    rows = list(event_rows(run))
    predictions = [r for r in rows if r['event'] in ('suspicion_started', 'prediction')]
    labels = [r for r in rows if r['event'] == 'label_resolved']
    episodes = {(r['node_id'], r['peer_id'], r['started_ms'], r['boot_id'])
                for r in rows if r['event'] == 'suspicion_started'}
    start = (run / 'fault-staged').stat().st_mtime if (run / 'fault-staged').exists() else None
    final = run / 'matched_resume_evidence.json'
    end = final.stat().st_mtime if final.exists() else None
    during = [r for r in predictions if start and end and start <=
              datetime.fromisoformat(r['utc']).timestamp() <= end]
    recovery_elections = {(r['term'], r['node_id']) for r in rows if r['event'] == 'leader_elected'
                          and start and end and start <= datetime.fromisoformat(r['utc']).timestamp() <= end}
    streams = {}
    for row in rows:
        if row['event'] == 'status':
            streams[row['stream_id']] = row
    traffic = Counter()
    for row in streams.values():
        traffic.update(row.get('udp_sent_payload_bytes', {}))
    return dict(predictions=len(predictions), suspicion_episodes=len(episodes),
                resolved_labels=len(labels), unresolved_labels=sum(r.get('label') == 'UNRESOLVED' for r in labels),
                local_updates=sum(r.get('trained', False) for r in labels),
                ready_predictions=sum(r['classifier_ready'] for r in predictions),
                applied_advice=sum(r['timer_applied'] for r in predictions),
                recovery_phase_predictions=len(during),
                recovery_phase_advice=sum(r['timer_applied'] for r in during),
                recovery_phase_ready=sum(r['classifier_ready'] for r in during),
                recovery_phase_elections=len(recovery_elections),
                recovery_fallback_reasons={reason: sum(r.get('fallback_reason') == reason for r in during)
                                           for reason in ('classifier_not_ready', 'high_entropy',
                                                          'ambiguous_silence', 'leadership_changed')},
                encoder_installs=sum(r['event'] == 'encoder_installed' for r in rows),
                scenario_read_failures=sum(r['event'] == 'scenario_read_failure' for r in rows),
                sampled_peer_cpu_ms=sum(r.get('process_cpu_ms', 0) for r in streams.values()),
                sampled_udp_payload_bytes=dict(traffic),
                flower_tcp_bytes=None, peak_process_memory_bytes=None,
                label_counts={name: sum(r.get('label') == name for r in labels)
                              for name in ('LINK_FAILURE', 'CRASH', 'HEALTHY_SLOW', 'UNRESOLVED')})


def verify_trial(arm, healthy, fault):
    from verify_loopback_recovery import audit_healthy, verify_fault
    from verify_native_learning import verify as verify_learning
    reference = audit_healthy(healthy)
    recovery = verify_fault(fault, healthy)
    if arm in ('local', 'dual'):
        replay = verify_learning(fault)
    else:
        replay = None
    summary = learning_summary(fault)
    if summary['scenario_read_failures']:
        raise ValueError('scenario file access failure')
    if arm == 'standard' and summary['applied_advice']:
        raise ValueError('standard policy applied advice')
    if arm in ('standard', 'witness', 'local') and summary['encoder_installs']:
        raise ValueError('non-sharing arm installed encoder')
    if arm == 'dual' and not summary['encoder_installs']:
        raise ValueError('dual arm did not install encoder')
    return dict(reference=reference, recovery=recovery, replay=replay, learning=summary)


def run_arm(protocol, arm, seed, port, folder):
    folder.mkdir(parents=True, exist_ok=False)
    settings = protocol['arms'][arm]
    options = folder / 'learning-options.json'
    options.write_text(json.dumps({'share_encoder': settings['share_encoder']}), encoding='utf8')
    result = dict(arm=arm, peer_seed=seed,
                  application_seed=seed + protocol['application_seed_offset'],
                  configuration=settings, python=sys.version.split()[0],
                  numpy=np.__version__, os=platform.platform(),
                  status='incomplete', attempts=[])
    try:
        for kind in ('healthy', 'fault'):
            stage = folder / kind
            stage.mkdir()
            command = trial_command(protocol, arm, seed, kind, port + (100 if kind == 'fault' else 0), options)
            attempt = run_command(command, stage, 600)
            result['attempts'].append(attempt)
            (folder / 'trial.json').write_text(json.dumps(result, indent=2), encoding='utf8')
            if attempt['exit_code'] or not attempt['run']:
                raise RuntimeError(f'{kind} process did not complete: {attempt["exit_code"]}')
        result['verification'] = verify_trial(arm, *(Path(a['run']) for a in result['attempts']))
        result['status'] = 'verified'
    except Exception as error:
        result['status'], result['error'] = 'failed', f'{type(error).__name__}: {error}'
    (folder / 'trial.json').write_text(json.dumps(result, indent=2), encoding='utf8')
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--arm', choices=('standard', 'witness', 'local', 'dual', 'all'), default='all')
    parser.add_argument('--phase', choices=('development', 'evaluation'), default='development')
    parser.add_argument('--port', type=int, default=21000)
    args = parser.parse_args()
    protocol = load_protocol()
    seeds = protocol['development_seeds'] if args.phase == 'development' else protocol['evaluation_seeds']
    if args.seed not in seeds:
        parser.error('seed is not in the predeclared phase')
    arms = protocol['initial_pilot']['balanced_order'] if args.arm == 'all' else [args.arm]
    results = []
    for index, arm in enumerate(arms):
        folder = STUDY / 'runs' / args.phase / f'seed-{args.seed}' / arm
        if folder.exists():
            parser.error(f'run already exists: {folder}')
        result = run_arm(protocol, arm, args.seed, args.port + 300 * index, folder)
        results.append(result)
        print(arm, result['status'], result.get('error', ''), flush=True)
    output = STUDY / 'runs' / args.phase / f'seed-{args.seed}' / 'summary.json'
    prior = json.loads(output.read_text()) if output.exists() else []
    results = prior + results
    output.write_text(json.dumps(results, indent=2), encoding='utf8')
    with output.with_suffix('.csv').open('w', newline='', encoding='utf8') as file:
        writer = csv.DictWriter(file, fieldnames=['arm', 'status', 'fault_to_manifest_s',
                                                  'applied_advice', 'recovery_phase_advice'])
        writer.writeheader()
        for row in results:
            proof = row.get('verification', {})
            run = Path(row['attempts'][-1]['run']) if row['attempts'] and row['attempts'][-1]['run'] else None
            evidence = run / 'matched_resume_evidence.json' if run else None
            faults = json.loads(evidence.read_text()).get('raft_faults', {}) if evidence and evidence.exists() else {}
            learning = proof.get('learning', {})
            writer.writerow(dict(arm=row['arm'], status=row['status'],
                                 fault_to_manifest_s=faults.get('commit_after_fault_s'),
                                 applied_advice=learning.get('applied_advice'),
                                 recovery_phase_advice=learning.get('recovery_phase_advice')))
    print(output, flush=True)


if __name__ == '__main__':
    main()
