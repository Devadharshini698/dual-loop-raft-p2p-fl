import argparse, json, os, shutil, subprocess as sp, sys, time, uuid, sqlite3
from datetime import datetime, timezone
from pathlib import Path
from sysconfig import get_path
from physical_testbed.supervise_flower import check_worker_logs, prefer_flower_scripts, wait_for_listener


def flower_run_config(rounds, session, checkpoint, application_seed):
    return (f"num-rounds={rounds} min-training-clients=5 seed={application_seed} "
            f"experiment-id='{session}' checkpoint-path='{checkpoint}'")


parser = argparse.ArgumentParser()
parser.add_argument('--study-case', default='')
parser.add_argument('--study-rounds', type=int, default=5)
parser.add_argument('--delivery-fault', choices=('', 'race', 'lost'), default='')
parser.add_argument('--delivery-mode', choices=('N0','N1','N2'), default='N0')
parser.add_argument('--blocked-client', choices=('', 'node1'), default='')
parser.add_argument('--refusal-port', type=int, default=23933)
parser.add_argument('--kill-before-aggregation' , action='store_true')
parser.add_argument('--raft-manifests', action='store_true')
parser.add_argument('--kill-during-checkpoint', action='store_true')
parser.add_argument('--raft-faults', action='store_true')
parser.add_argument('--replace-between-rounds', action='store_true',
                    help='stop and restart the Raft leader after round 1 completes')
parser.add_argument('--verify-missing-payload', action='store_true')
parser.add_argument('--profile-healthy', action='store_true')
parser.add_argument('--healthy-only', action='store_true',
                    help='verify two committed Flower rounds without injecting faults')
parser.add_argument('--recovery-policy', choices=('standard', 'witness', 'ml'))
parser.add_argument('--scenario',type=Path)
parser.add_argument('--post-restoration-evidence', action='store_true',
                    help='observe one fixed real UDP outage before the measured directional fault')
parser.add_argument('--validation-encoder',choices=['original','lossless','int16'])
parser.add_argument('--port', type=int, default=18700)
parser.add_argument('--learn-cycles', type=int, default=0,
                    help='exercise native online learning before starting Flower')
parser.add_argument('--matched-preconditioning', action='store_true',
                    help='give every policy the same final follower restart after network exposure')
parser.add_argument('--udp-only', action='store_true', help='run the learning experiment without Flower')
parser.add_argument('--peer-seed', type=int, default=42)
parser.add_argument('--application-seed', type=int, default=42)
parser.add_argument('--learning-options', type=Path, help='JSON with native learning settings')
args = parser.parse_args()
if args.peer_seed < 0:
    parser.error("peer seed must be nonnegative")
if args.application_seed < 0:
    parser.error("application seed must be nonnegative")
options = json.loads(args.learning_options.read_text(encoding="utf8")) if args.learning_options else {}
if not isinstance(options, dict) or not set(options) <= {
        "class_weighting", "replay_per_class", "slow_observations", "witness_weighting",
        "min_witnesses", "temperature", "link_threshold", "crash_threshold", "share_encoder"}:
    parser.error("invalid native learning settings")
if not 0 <= args.learn_cycles <= 100 or (args.udp_only and not args.learn_cycles and not args.scenario):
    parser.error("use 1–100 learning cycles or a scenario for --udp-only")
if args.matched_preconditioning and args.learn_cycles != 60:
    parser.error("matched preconditioning requires 60 network cycles")
if args.learn_cycles and (args.validation_encoder or (not args.udp_only and not args.raft_manifests)):
    parser.error("learned encoders require a separate run and manifest mode for Flower")
if args.raft_faults and (not args.raft_manifests or args.kill_during_checkpoint or args.kill_before_aggregation):
    parser.error("--raft-faults requires --raft-manifests and its own fault bundle")
if args.kill_before_aggregation and (not args.raft_manifests or args.kill_during_checkpoint):
    parser.error("--kill-before-aggregation requires --raft-manifests and its own fault bundle")
if args.verify_missing_payload and not args.raft_faults:
    parser.error("--verify-missing-payload requires --raft-faults")
if args.replace_between_rounds and (not args.raft_manifests or args.raft_faults
                                    or args.kill_before_aggregation or args.kill_during_checkpoint
                                    or args.healthy_only or args.udp_only):
    parser.error("--replace-between-rounds requires its own manifest recovery run")
if args.healthy_only and (not args.raft_manifests or args.udp_only or args.raft_faults
                          or args.kill_before_aggregation or args.kill_during_checkpoint):
    parser.error("--healthy-only requires manifest mode without fault injection")
if args.recovery_policy is not None:
    options["recovery_policy"] = args.recovery_policy
    if args.recovery_policy != "ml":
        options["share_encoder"] = False
if not 1024<=args.port<=65000:
    parser.error("invalid loopback port base")
from loopback_scenario import read_scenario
scenario=read_scenario(args.scenario) if args.scenario else None
if scenario and scenario['trigger'] == 'after_learning':
    if not args.udp_only or args.raft_manifests or args.raft_faults:
        parser.error("after_learning scenario requires standalone UDP mode")
elif scenario and (not args.raft_manifests or
                   (scenario['recovery'] == 'consecutive_leader_crashes') != args.raft_faults):
    parser.error("--scenario recovery must match --raft-faults and requires manifests")
if args.post_restoration_evidence and (not scenario or scenario['recovery'] != 'none'
                                        or args.healthy_only):
    parser.error("post-restoration evidence requires a directional fault trial")
root = Path.cwd()
run = root / 'work' / ('loopback-' + uuid.uuid4().hex[:8])
run.mkdir(parents=True)
print(run, flush=True)
from experiment_artifacts import provenance, sidecar
metadata = provenance("native_dual_loop" if args.learn_cycles else "native_loopback", args.peer_seed,
                      {"arguments": sys.argv[1:], "peers": 5, "clients": 0 if args.udp_only else 5,
                       "peer_seed": args.peer_seed, "application_seed": args.application_seed,
                       "learning_options": options,
                       "data_splits": {"train": 90, "validation": 30, "test": 30},
                       "scenario": globals().get("scenario"), "run": run.name},
                      "Native Raft UDP" if args.udp_only else "Native Raft UDP, Flower loopback sockets and SQLite checkpoints",
                      "Process logs, observed protocol events, persisted commit prefixes and round digests")
(run / "provenance.json").write_text(json.dumps(metadata, indent=2), encoding="utf8")
scripts = get_path('scripts')
env = prefer_flower_scripts(dict(os.environ, FLWR_HOME=str(run/'flower'),
                                  PYTHONUNBUFFERED='1', NO_PROXY='localhost,127.0.0.1'), scripts)
(run/'flower').mkdir()
if args.validation_encoder:
    if not scenario:
        parser.error('validation requires a scenario')
    env['DUAL_LOOP_VALIDATION_ENCODER']=args.validation_encoder
if args.profile_healthy or args.validation_encoder:
    (run/'profile').mkdir()
    env['DUAL_LOOP_PROFILE']=str(run/'profile')
    env['PYTHONPATH']=str(root/'tools'/'loopback_profile')+os.pathsep+env.get('PYTHONPATH','')
if scenario or args.learn_cycles:
    env["DUAL_LOOP_SCENARIO_DIR"]=str(run)
if args.raft_manifests:
    env['DUAL_LOOP_FLOWER_MANIFEST_DIR']=str(run/'inbox')
(run/'flower'/'config.toml').write_text(f'[superlink.localtest]\naddress = "127.0.0.1:{args.port}"\ninsecure = true\n')
def command(name):
    executable = shutil.which(name, path=scripts)
    if executable is None:
        raise RuntimeError(f"{name} is missing from the current Python environment")
    return executable

children = []
process_names = {}
nodes = [dict(node_id=f'node{i+1}', host='127.0.0.1', raft_port=args.port+100+i,
              flower_partition=i, data_interface='loopback') for i in range(5)]
config = run/'lab.json'
config.write_text(json.dumps(dict(cluster_id='loopback',nodes=nodes,state_root=str(run/'state'),
                                  evidence_root=str(run/'runs'), **options)))
from physical_testbed.config import load_lab_config
load_lab_config(config)
def start(name, args):
    with (run/f'{name}.log').open('wb') as log:
        p=sp.Popen(args,cwd=root,env=env,stdout=log,stderr=sp.STDOUT)
    children.append(p)
    process_names[p.pid] = name
    return p


def status():
    result=[]
    for p in (run/'runs'/'demo').glob('status-*.json'):
        try: result.append(json.loads(p.read_text()))
        except (OSError,ValueError): pass
    return result
def launch_node(n, suffix=''):
    adapter = 'run_loopback_peer' if scenario or args.learn_cycles else 'physical_testbed.node'
    n['process']=start(n['node_id']+suffix,[sys.executable,'-m',adapter,
                     '--config',str(config),'--node-id',n['node_id'],'--run-id','demo',
                     '--seed',str(args.peer_seed)])


def stop_node(n):
    assert n['process'].poll() is None
    n['process'].kill()
    n['process'].wait(timeout=10)


def wait_for(predicate, description, timeout=180):
    limit=time.monotonic()+timeout
    while time.monotonic()<limit:
        result=predicate()
        if result:
            return result
        time.sleep(.1)
    raise TimeoutError(description)


def live_leader():
    live={n['node_id']:n for n in nodes if n['process'].poll() is None}
    views=[s for s in status() if s['node_id'] in live]
    for view in sorted(views,key=lambda s:s['term'],reverse=True):
        if view['role']=='LEADER' and sum(
            s['term']==view['term'] and s['leader_id']==view['node_id'] for s in views
        )>=3:
            return live[view['node_id']]
    return None


def committed_manifests(session,round_id):
    found={}
    for path in (run/'state').glob('node*.json'):
        try:
            state=json.loads(path.read_text())
        except (OSError,ValueError):
            continue
        for index,(term,entry) in enumerate(state['log'][:state['commit_index']+1]):
            if isinstance(entry,dict) and (entry.get('session'),entry.get('round'))==(session,round_id):
                found[path.stem]=dict(index=index,term=term,manifest=entry)
                break
    return found


def fault_app(staged, request, committed, release):
    injected=run/'raft-fault-app'
    shutil.copytree(root/'flowerapp',injected,ignore=shutil.ignore_patterns('__pycache__'))
    path=injected/'dual_loop_flower'/'server_app.py'
    text=path.read_text(encoding='utf8')
    needle='        index,term=self.manifest_commit.authorize(manifest)'
    assert text.count(needle)==1
    hook=f"""        import os, time
        from pathlib import Path
        Path({str(staged)!r}).touch()
        while not Path({str(request)!r}).exists():
            time.sleep(.05)
{needle}
        Path({str(committed)!r}).touch()
        while not Path({str(release)!r}).exists():
            time.sleep(.05)
        os._exit(74)
"""
    path.write_text(text.replace(needle,hook),encoding='utf8')
    return injected


def directed_outage(leader, others):
    if not scenario:
        return leader, others
    before=status()
    start_ns=time.monotonic_ns()
    started_utc=datetime.now(timezone.utc).isoformat()
    event=dict(id=f"{scenario['trigger']}-directional-{scenario['duration_ms']}",
               start=start_ns,end=start_ns+scenario['duration_ms']*1000000,
               **{'from':leader['node_id'],'to':others[0]['node_id']})
    temporary=run/'outage.tmp'
    temporary.write_text(json.dumps(event))
    from physical_testbed.store import replace_file
    replace_file(temporary,run/'outage.json')
    time.sleep(scenario['duration_ms']/1000)
    (run/'directional-fault.json').write_text(json.dumps(dict(
        **event, started_utc=started_utc, ended_utc=datetime.now(timezone.utc).isoformat(),
        pre_fault_status=before)))
    leader=wait_for(live_leader,'no leader after directed outage',timeout=15)
    return leader,[n for n in nodes if n is not leader]


def post_restoration_evidence():
    if not args.post_restoration_evidence:
        return
    from physical_testbed.dual_trial import outage
    leader=wait_for(live_leader,'no leader before post-restoration evidence')
    observer=next(n for n in nodes if n is not leader)
    before=status()
    started=datetime.now(timezone.utc).isoformat()
    outage(run,leader['node_id'],[observer['node_id']],lambda *a,**k: None,'refresh')
    time.sleep(.8)
    after=status()
    (run/'post-restoration-evidence.json').write_text(json.dumps(dict(
        id='learning-refresh',source=leader['node_id'],observer=observer['node_id'],
        started_utc=started,ended_utc=datetime.now(timezone.utc).isoformat(),
        pre_status=before,post_status=after),indent=2))


def udp_intervention():
    original=wait_for(live_leader,'no leader before UDP intervention')
    others=[n for n in nodes if n is not original]
    directed_outage(original, others)
    time.sleep(.8)
    current=wait_for(live_leader,'no leader after UDP outage',timeout=15)
    marker=run/'directional-fault.json'
    fault=json.loads(marker.read_text(encoding='utf8'))
    fault['post_window_utc']=datetime.now(timezone.utc).isoformat()
    fault['leader_after_window']=current['node_id']
    marker.write_text(json.dumps(fault,indent=2))
    before=status()
    started=datetime.now(timezone.utc).isoformat()
    old_pid=current['process'].pid
    stop_node(current)
    old_exit_code=current['process'].returncode
    successor=wait_for(live_leader,'no successor after UDP leader crash',timeout=20)
    observed=datetime.now(timezone.utc).isoformat()
    launch_node(current,'-udp-restart')
    wait_for(lambda: len(status()) == 5 and current['process'].poll() is None,
             'UDP peer did not restart',timeout=15)
    (run/'leader-crash-fault.json').write_text(json.dumps(dict(
        old_leader=current['node_id'], new_leader=successor['node_id'],
        old_pid=old_pid, started_utc=started, successor_utc=observed,
        pre_fault_status=before, old_exit_code=old_exit_code),indent=2))


def restore_after_fault(leader, halted, committed, release, app, fault_time):
    for n in halted:
        launch_node(n,'-restored')
    successor=wait_for(live_leader,'no successor after quorum restoration',timeout=15)
    wait_for(committed.exists,'no Flower manifest commitment after restoration',timeout=18)
    committed_time=time.monotonic()
    evidence=committed_manifests('resume',2)
    assert evidence and successor is not leader
    with sqlite3.connect(run/'resume.db') as db:
        assert db.execute('SELECT round FROM checkpoint').fetchone()==(1,)
    stop_node(successor)
    second_fault_time=time.monotonic()
    second=wait_for(live_leader,'no second successor with three survivors',timeout=20)
    assert second not in (leader,successor)
    second_time=time.monotonic()
    release.touch()
    app.wait(timeout=120)
    for n in (leader,successor):
        launch_node(n,'-restart')
    wait_for(live_leader,'no stable quorum before Flower resume',timeout=20)
    return dict(first_leader=leader['node_id'],first_successor=successor['node_id'],
                second_successor=second['node_id'],commit_after_fault_s=committed_time-fault_time,
                second_handover_after_commit_s=second_time-committed_time,
                second_failover_s=second_time-second_fault_time, uncommitted_entry_observed=True,committed=evidence)


def raft_fault_case(submit):
    staged,request,committed,release=(run/name for name in
                                     ('fault-staged','fault-request','fault-quorum-committed','fault-release'))
    injected=fault_app(staged,request,committed,release)
    app=submit('resume',1,'raft-fault',injected)
    wait_for(staged.exists,'ServerApp did not stage contributions')
    leader=wait_for(live_leader,'no verified initial Raft leader')
    others=[n for n in nodes if n is not leader]
    leader,others=directed_outage(leader,others)
    halted=others[:3]
    fault_time=time.monotonic()
    # Keep the leader and one follower alive so the proposal can be appended without committing.
    for n in halted:
        stop_node(n)
    request.touch()
    wait_for(lambda:list((run/'inbox').glob('*.json')) and any(
             json.loads(p.read_text())['round']==2 for p in (run/'inbox').glob('*.json')),
             'round 2 request was not published')
    def proposal_written():
        path=run/'state'/f"{leader['node_id']}.json"
        state=json.loads(path.read_text())
        return any(isinstance(entry,dict) and (entry.get('session'),entry.get('round'))==('resume',2)
                   for _,entry in state['log'][state['commit_index']+1:])
    wait_for(proposal_written,'leader never persisted an uncommitted proposal',timeout=8)
    stop_node(leader)
    assert not committed_manifests('resume',2)
    assert not committed.exists()
    with sqlite3.connect(run/'resume.db') as db:
        assert db.execute('SELECT round FROM checkpoint').fetchone()==(1,)
    return restore_after_fault(leader, halted, committed, release, app, fault_time)


try:
    for n in nodes:
        launch_node(n)
    wait_for(live_leader, 'no verified initial Raft leader', timeout=20)
    if args.learn_cycles:
        from physical_testbed.dual_trial import exercise
        exercise(run, nodes, args.learn_cycles, launch_node, stop_node, status, wait_for,
                 final_restart="always" if args.matched_preconditioning else "versioned")
    if args.udp_only:
        if scenario:
            post_restoration_evidence()
            udp_intervention()
        from physical_testbed.dual_trial import finish_udp_trial
        finish_udp_trial(run, status, wait_for)
        sys.exit(0)
    link = start('superlink',[command('flower-superlink'),'--insecure','--host','127.0.0.1','--port',str(args.port),'--database',str(run/'flower.db'),'--disable-runtime-dependency-installation'])
    wait_for_listener(link, '127.0.0.1', args.port, 'Flower SuperLink')
    print([(s["node_id"],s["role"]) for s in status()],flush=True)
    supernodes = []
    for i,n in enumerate(nodes):
        path=(run/'runs'/'demo'/f"status-{n['node_id']}.json").as_posix()
        process = start(f'supernode{i}',[command('flower-supernode'),'--insecure','--superlink',f'127.0.0.1:{args.port}','--host','127.0.0.1','--port',str(args.port+20+i),'--node-config',f"partition-id={i} node-id='{n['node_id']}' raft-status-path='{path}'"])
        supernodes.append(process)
    for i, process in enumerate(supernodes):
        wait_for_listener(process, '127.0.0.1', args.port+20+i, f'Flower SuperNode {i}')

    def submit(name, rounds=2, log_name=None, app_path="flowerapp", checkpoint_name=None):
        checkpoint=(run/f'{checkpoint_name or name}.db').as_posix()
        cfg=flower_run_config(rounds, name, checkpoint, args.application_seed)
        if args.delivery_mode != 'N0':
            cfg += (f" delivery-mode='{args.delivery_mode}' blocked-client='{args.blocked_client}'"
                    f" delivery-fault='{args.delivery_fault}' refusal-port={args.refusal_port}")
        if args.study_case and args.delivery_mode != 'N0':
            protocol=json.loads(Path("results/revision11/11_8b/protocol.json").read_text())
            schedule=protocol['schedules'].get(args.study_case,{})
            if args.study_case in ('C3','C4','C5'):
                schedule={'2':[1]}
            if args.study_case == 'MR8' and log_name=='study1':
                schedule={}
            (run/'schedule.json').write_text(json.dumps(dict(study=args.study_case,
                                                study_dir=run.as_posix(),schedule=schedule)))
            cfg+=f" study-directory='{run.as_posix()}'"
        if log_name == 'resume-first':
            cfg += " final-test=false"
        if args.raft_manifests:
            cfg+=f" manifest-inbox='{(run/'inbox').as_posix()}' raft-state-directory='{(run/'state').as_posix()}'"
        return start(log_name or name,[command('flwr'),'run',str(app_path),'localtest','--run-config',cfg,'--stream'])
    def check(name):
        with sqlite3.connect(run/f'{name}.db') as db:
            row=db.execute('SELECT round,term,leader,digest FROM checkpoint').fetchone()
        print(name,row,flush=True)
        if not row or row[0]!=2:raise RuntimeError(f'{name} did not checkpoint both rounds')
    started=time.time()
    if args.study_case:
        from study118b import execute
        execute(args, run, submit)
        sys.exit(0)
    healthy=submit('healthy')
    def healthy_finished():
        check_worker_logs(run)
        for name, process in [('Flower SuperLink', link),
                              *((f'Flower SuperNode {i}', p) for i, p in enumerate(supernodes))]:
            if process.poll() is not None:
                raise RuntimeError(f'{name} exited during healthy training (exit code {process.returncode})')
        return healthy.poll() is not None
    wait_for(healthy_finished, 'healthy CLI failed to finish', timeout=260)
    if healthy.returncode:raise RuntimeError('healthy CLI failed')
    check('healthy')
    if args.raft_manifests:
        from verify_loopback_recovery import audit_healthy, converged_prefix
        wait_for(lambda: converged_prefix(run, session="healthy"), "healthy manifests did not converge")
        (run/'healthy-evidence.json').write_text(json.dumps(audit_healthy(run), indent=2), encoding="utf8")
    if args.healthy_only:
        sys.exit(0)
    if args.validation_encoder:
        (run/'healthy-interval.json').write_text(json.dumps([started,time.time()]))
        started=time.time()
    if args.profile_healthy:
        (run/'interval.json').write_text(json.dumps([started,time.time()]))
        sys.exit(0)
    first=submit('resume',1,'resume-first')
    if first.wait(timeout=260):raise RuntimeError('first session CLI failed')
    with sqlite3.connect(run/'resume.db') as db:
        if db.execute('SELECT round FROM checkpoint').fetchone()!=(1,):
            raise RuntimeError('first Flower submission returned without a round-1 checkpoint')
    between_round_evidence=None
    if args.replace_between_rounds:
        original=wait_for(live_leader,'no leader between Flower rounds')
        wait_for(lambda: len(committed_manifests('resume',1))==5,
                 'round-1 manifest did not converge before leader replacement',timeout=20)
        pre_fault_status=status()
        started_utc=datetime.now(timezone.utc).isoformat()
        failure_time=time.monotonic()
        old_process=original['process']
        stop_node(original)
        successor=wait_for(live_leader,'no successor between Flower rounds',timeout=20)
        assert successor is not original
        successor_utc=datetime.now(timezone.utc).isoformat()
        failover_s=time.monotonic()-failure_time
        launch_node(original,'-between-round-restart')
        wait_for(lambda: original['process'].poll() is None and
                 len(committed_manifests('resume',1))==5,
                 'restarted leader did not retain the committed round',timeout=20)
        between_round_evidence=dict(old_leader=original['node_id'],
                                    new_leader=successor['node_id'],old_pid=old_process.pid,
                                    old_exit_code=old_process.returncode,
                                    started_utc=started_utc, successor_utc=successor_utc,
                                    pre_fault_status=pre_fault_status,
                                    failover_s=failover_s,committed_round=1)
        (run/'between-round-fault.json').write_text(json.dumps(between_round_evidence,indent=2))
    if scenario and scenario['recovery'] == 'none':
        post_restoration_evidence()
        original=wait_for(live_leader,'no leader before directed outage')
        others=[n for n in nodes if n is not original]
        directed_outage(original, others)
        time.sleep(.8)
        after=wait_for(live_leader,'no leader after directed outage',timeout=15)
        fault=json.loads((run/'directional-fault.json').read_text(encoding='utf8'))
        fault['post_window_utc']=datetime.now(timezone.utc).isoformat()
        fault['leader_after_window']=after['node_id']
        (run/'directional-fault.json').write_text(json.dumps(fault,indent=2))
    if args.kill_during_checkpoint:
        injected=run/'fault-app'
        shutil.copytree(root/'flowerapp',injected,ignore=shutil.ignore_patterns('__pycache__'))
        source=injected/'dual_loop_flower'/'checkpoint.py'
        needle="            db.execute('INSERT OR REPLACE INTO checkpoint"
        code=source.read_text(encoding='utf8')
        if code.count(needle)!=1:raise RuntimeError('checkpoint fault seam changed')
        marker=run/'checkpoint-kill.json'
        hook=f"""            if round_id == 2:
                import os
                Path({str(marker)!r}).write_text(json.dumps(dict(pid=os.getpid(),round=round_id)))
                os._exit(73)
"""
        source.write_text(code.replace(needle,hook+needle),encoding='utf8')
        killed=submit('resume',1,'resume-killed',injected)
        killed.wait(timeout=260)
        if not marker.exists():raise RuntimeError('native ServerApp did not reach checkpoint seam')
        with sqlite3.connect(run/'resume.db') as db:
            assert db.execute('SELECT round FROM checkpoint').fetchone()==(1,)
            assert db.execute('SELECT COUNT(*) FROM completed_round').fetchone()==(1,)
        print('native ServerApp killed; round 2 transaction rolled back',flush=True)
    boundary_evidence=None
    if args.kill_before_aggregation:
        injected=run/'before-aggregate-app'
        shutil.copytree(root/'flowerapp',injected,ignore=shutil.ignore_patterns('__pycache__'))
        source=injected/'dual_loop_flower'/'server_app.py'
        marker=run/'before-aggregate.json'
        code=source.read_text(encoding='utf8')
        seam="            results,receipts,duplicates = deduplicate(results,context,self.checkpoint._validate)"
        hook="""            from copy import deepcopy
            original=results[0]
            for key,value in (('receipt_round',0),('receipt_base','wrong')):
                bad=deepcopy(original[1])
                bad.metrics[key]=value
                assert deduplicate([*results,(original[0],bad)],context,self.checkpoint._validate)[0] is None
            conflict=deepcopy(original[1])
            conflict.num_examples+=1
            assert deduplicate([*results,(original[0],conflict)],context,self.checkpoint._validate)[0] is None
            results=[*results,original]
"""
        commit_seam='        arrays=self.manifest_commit.aggregate(context,manifest,records)'
        exit_hook=f"""        import json,os
        from pathlib import Path
        assert duplicates==1 and len(records)==5
        Path({str(marker)!r}).write_text(json.dumps(dict(duplicates_received=duplicates,
            unique_staged=len(records),stale_and_conflicting_rejected=True)))
        os._exit(75)
"""
        assert code.count(seam)==code.count(commit_seam)==1
        source.write_text(code.replace(seam,hook+seam).replace(commit_seam,exit_hook+commit_seam),encoding='utf8')
        failed=submit('resume',1,'before-aggregation',injected)
        failed.wait(timeout=260)
        if not marker.exists():raise RuntimeError('native pre-aggregation fault not reached')
        boundary_evidence=json.loads(marker.read_text())
        assert not committed_manifests('resume',2)
        with sqlite3.connect(run/'resume.db') as db:
            assert db.execute('SELECT round FROM checkpoint').fetchone()==(1,)
        print('native ServerApp stopped before aggregation; one unique set staged',flush=True)
    fault_evidence=raft_fault_case(submit) if args.raft_faults else None
    if args.verify_missing_payload:
        with sqlite3.connect(run/'resume.db') as source, sqlite3.connect(run/'missing.db') as target:
            source.backup(target)
            target.execute("DELETE FROM staged_round WHERE session='resume' AND round=2")
        missing=submit('resume',1,'missing-payload',checkpoint_name='missing')
        missing.wait(timeout=260)
        assert 'durable contribution payloads are missing' in (run/'missing-payload.log').read_text(encoding='utf8',errors='replace')
        with sqlite3.connect(run/'missing.db') as db:
            assert db.execute('SELECT round FROM checkpoint').fetchone()==(1,)
        fault_evidence['missing_payload_rejected']=True
    resume_start=time.monotonic()
    resumed=submit('resume',1,'resume-second')
    if resumed.wait(timeout=260):raise RuntimeError('resumed CLI failed')
    check('resume')
    if args.validation_encoder:
        (run/'interrupted-interval.json').write_text(json.dumps([started,time.time()]))
    if fault_evidence is not None:
        fault_evidence['resume_submit_to_finish_s']=time.monotonic()-resume_start
        states=[json.loads(p.read_text()) for p in (run/'state').glob('node*.json')]
        for a in states:
            for b in states:
                through=min(a['commit_index'],b['commit_index'])+1
                assert a['log'][:through]==b['log'][:through]
        fault_evidence['final_commit_indexes']=[s['commit_index'] for s in states]
    with sqlite3.connect(run/'healthy.db') as a, sqlite3.connect(run/'resume.db') as b:
        query='SELECT round,base,digest,receipts FROM completed_round ORDER BY round'
        def normalized(db):
            return [(rid,base,digest,[{k:v for k,v in r.items() if k not in ('contribution_id','signature')}
                                     for r in json.loads(receipts)])
                    for rid,base,digest,receipts in db.execute(query)]
        match=normalized(a)==normalized(b)
        if match and args.raft_manifests:
            from verify_loopback_recovery import verify
            verified=verify(run)
        else:
            verified=None
        temporary=run/'matched_resume_evidence.tmp'
        temporary.write_text(json.dumps(dict(
            verified=verified,
            matched=match, forced_serverapp_death=args.kill_during_checkpoint or args.raft_faults or args.kill_before_aggregation,
            boundary_fault=boundary_evidence,
            between_round_replacement=between_round_evidence,
            raft_faults=fault_evidence,
            rounds=[dict(round=rid,base=base,digest=digest,accepted=len(receipts))
                    for rid,base,digest,receipts in normalized(a)]),indent=2))
        temporary.replace(run/'matched_resume_evidence.json')
        print('matched journal and final model',match,flush=True)
        if not match:raise RuntimeError('matched resume differs')
finally:
    failure = sys.exc_info()[1]
    for p in reversed(children):
        if p.poll() is None:p.terminate()
    for p in children:
        try:
            p.wait(timeout=10)
        except sp.TimeoutExpired:
            p.kill()
            p.wait(timeout=10)
    (run/'processes.json').write_text(json.dumps({
        "processes": [dict(name=process_names[p.pid], pid=p.pid, exit_code=p.returncode)
                      for p in children],
        "error": repr(failure) if failure is not None and not isinstance(failure, SystemExit) else None
    }, indent=2), encoding="utf8")
    if args.learn_cycles:
        from physical_testbed.dual_audit import audit
        result = audit(run, metadata)
        if result["errors"] and sys.exc_info()[0] in (None, SystemExit):
            raise RuntimeError("native learning audit failed")
    for name in ("fault-event.json", "final-raft.json", "matched_resume_evidence.json",
                 "directional-fault.json",
                 "leader-crash-fault.json",
                 "post-restoration-evidence.json",
                 "outage.json", "healthy-interval.json", "interrupted-interval.json", "interval.json",
                 "processes.json", "healthy-evidence.json", "between-round-fault.json"):
        if (run/name).is_file():
            sidecar(run/name, metadata)



