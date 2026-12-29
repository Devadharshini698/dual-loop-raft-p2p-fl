"""Prospective Windows loopback trial only. No changes to Raft decisions."""
import json
import os
import threading
import time
from pathlib import Path

LEADERS={'L1':'before','C11':'append','C12':'commit','CF3':'append','L3':'before'}
GROUP=set(LEADERS)|{'L2','CF6'}


def event(root,node,phase,rid,**details):
    row=dict(phase=phase,node=node.node_id,term=node.current_term,boot=node.boot_id,
             pid=os.getpid(),ns=time.monotonic_ns(),round=rid,commit=node.commit_index,**details)
    with (root/f'peer-{node.node_id}.jsonl').open('a') as out:
        out.write(json.dumps(row)+'\n')
        out.flush()
        os.fsync(out.fileno())
    return row


def note(node,phase,value=None):
    case=os.environ.get('MR33_CASE')
    if case not in GROUP:
        return
    root=Path(os.environ['DUAL_LOOP_FLOWER_MANIFEST_DIR']).parent
    if phase=='election':
        event(root,node,phase,0,voters=sorted(node._votes))
        return
    if not isinstance(value,dict) or value.get('type')!='flower_round':
        return
    rid=value['round']
    pos=node.commit_index if phase=='commit' else len(node.log)-1
    row=event(root,node,phase,rid,index=pos,acks=sorted(node._acks.get(pos,[])),manifest=value)
    if LEADERS.get(case)==phase and rid==(4 if case=='L3' else 2):
        try:
            with (root/'leader-death.json').open('x') as out:
                json.dump(row,out)
                out.flush()
                os.fsync(out.fileno())
        except FileExistsError:
            return
        os._exit(86)


def minority(node):
    case=os.environ.get('MR33_CASE')
    if case not in ('L2','CF6') or node.role.name!='LEADER':
        return
    root=Path(os.environ['DUAL_LOOP_FLOWER_MANIFEST_DIR']).parent
    if not (root/'minority').exists() or (root/'two-voters').exists():
        return
    index=len(node.log)-1
    if index==node.commit_index+1 and len(node._acks.get(index,[]))==2:
        event(root,node,'minority',node.log[index].value['round'],index=index,acks=sorted(node._acks[index]))
        (root/'two-voters').touch(exist_ok=False)


def watch_quorum(root,ns):
    leader=ns['live_leader']()
    if not leader:
        raise ValueError('leader missing before quorum fault')
    targets=[n for n in ns['nodes'] if n is not leader][:3]
    for n in targets:
        ns['stop_node'](n)
    if sum(n['process'].poll() is None for n in ns['nodes'])!=2:
        raise ValueError('wrong survivor set')
    stamp=time.monotonic_ns()
    (root/'minority').touch(exist_ok=False)
    ns['wait_for']((root/'two-voters').exists,'no two-voter observation',timeout=15)
    rid=4 if ns['args'].study_case=='CF6' else 2
    if ns['committed_manifests']('healthy',rid):
        raise ValueError('unexpected minority commitment')
    return targets,stamp


def watch(ns,done,errors):
    run,case=ns['run'],ns['args'].study_case
    try:
        while not done.wait(.025):
            if case in LEADERS:
                targets=[n for n in ns['nodes'] if n['process'].poll()==86]
                if not targets:
                    continue
                victim,=targets
                record=json.loads((run/'leader-death.json').read_text())
                if victim['node_id']!=record['node']:
                    raise ValueError('unexpected exit')
                stamp=time.monotonic_ns()
                ns['wait_for'](ns['live_leader'],'no successor',timeout=20)
            elif (run/'halt-followers').exists():
                targets,stamp=watch_quorum(run,ns)
            else:
                continue
            stopped=[dict(node=n['node_id'],pid=n['process'].pid,exit=n['process'].returncode) for n in targets]
            restore=time.monotonic_ns()
            for n in targets:
                ns['launch_node'](n,'-restored')
            with (run/'replacement.json').open('x') as f:
                json.dump(dict(stopped=stopped,observed=stamp,restart=restore,
                               new_pids=[n['process'].pid for n in targets]),f)
            return
    except Exception as error:
        errors.append(error)


def run_controlled(ns,execute,submit):
    run,args=ns['run'],ns['args']
    if args.study_case not in GROUP:
        return execute(args,run,submit)
    done,errors=threading.Event(),[]
    monitor=threading.Thread(target=watch,args=(ns,done,errors))
    monitor.start()
    try:
        execute(args,run,submit)
    finally:
        done.set()
        monitor.join()
        if errors:
            raise errors[0]
    if not (run/'replacement.json').is_file():
        raise ValueError('intervention missing')

