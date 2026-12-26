import json, os, subprocess as sp, sys, time, uuid, sqlite3
from pathlib import Path

root = Path.cwd()
run = root / 'work' / ('loopback-' + uuid.uuid4().hex[:8])
run.mkdir(parents=True)
print(run, flush=True)
from experiment_artifacts import provenance, sidecar
metadata = provenance("native_loopback", 42,
                      {"arguments": sys.argv[1:], "peers": 5, "clients": 5,
                       "data_splits": {"train": 90, "validation": 30, "test": 30},
                       "scenario": globals().get("scenario"), "run": run.name},
                      "Native Raft UDP, Flower loopback sockets and SQLite checkpoints",
                      "Process logs, observed protocol events, persisted commit prefixes and round digests")
(run / "provenance.json").write_text(json.dumps(metadata, indent=2), encoding="utf8")
env = dict(os.environ, FLWR_HOME=str(run/'flower'), PYTHONUNBUFFERED='1', NO_PROXY='localhost,127.0.0.1')
(run/'flower').mkdir()
(run/'flower'/'config.toml').write_text('[superlink.localtest]\naddress = "127.0.0.1:18700"\ninsecure = true\n')
scripts = Path(sys.executable).parent
children = []
nodes = [dict(node_id=f'node{i+1}', host='127.0.0.1', raft_port=18800+i,
              flower_partition=i, data_interface='loopback') for i in range(5)]
config = run/'lab.json'
config.write_text(json.dumps(dict(cluster_id='loopback',nodes=nodes,state_root=str(run/'state'),evidence_root=str(run/'runs'))))
def start(name, args):
    with (run/f'{name}.log').open('wb') as log:
        p=sp.Popen(args,cwd=root,env=env,stdout=log,stderr=sp.STDOUT)
    children.append(p)
    return p
def status():
    result=[]
    for p in (run/'runs'/'demo').glob('status-*.json'):
        try: result.append(json.loads(p.read_text()))
        except (OSError,ValueError): pass
    return result
try:
    for n in nodes:
        n['process'] = start(n['node_id'],[sys.executable,'-m','physical_testbed.node','--config',str(config),'--node-id',n['node_id'],'--run-id','demo'])
    start('superlink',[str(scripts/'flower-superlink.exe'),'--insecure','--host','127.0.0.1','--port','18700','--database',str(run/'flower.db'),'--disable-runtime-dependency-installation'])
    time.sleep(5)
    print([(s["node_id"],s["role"]) for s in status()],flush=True)
    for i,n in enumerate(nodes):
        path=(run/'runs'/'demo'/f"status-{n['node_id']}.json").as_posix()
        start(f'supernode{i}',[str(scripts/'flower-supernode.exe'),'--insecure','--superlink','127.0.0.1:18700','--host','127.0.0.1','--port',str(18720+i),'--node-config',f"partition-id={i} node-id='{n['node_id']}' raft-status-path='{path}'"])
    time.sleep(6)

    def submit(name):
        checkpoint=(run/f'{name}.db').as_posix()
        cfg=f"num-rounds=2 min-training-clients=5 experiment-id='{name}' checkpoint-path='{checkpoint}'"
        return start(name,[str(scripts/'flwr.exe'),'run','flowerapp','localtest','--run-config',cfg,'--stream'])
    def check(name):
        with sqlite3.connect(run/f'{name}.db') as db:
            row=db.execute('SELECT round,term,leader,digest FROM checkpoint').fetchone()
        print(name,row,flush=True)
        if row[0]!=2:raise RuntimeError(f'{name} did not checkpoint both rounds')
    healthy=submit('healthy')
    if healthy.wait(timeout=260):raise RuntimeError('healthy CLI failed')
    check('healthy')
    fault=submit('fault')
    deadline=time.monotonic()+150
    while time.monotonic()<deadline and fault.poll() is None:
        log=(run/'fault.log').read_text(encoding='utf8',errors='replace')
        if 'configure_fit: strategy sampled' in log:
            current=[s for s in status() if s['role']=='LEADER']
            if len(current)==1:
                node=next(n for n in nodes if n['node_id']==current[0]['node_id'])
                node['process'].kill()
                node['process'].wait(timeout=10)
                (run/'fault-event.json').write_text(json.dumps(current[0]))
                print('killed Raft leader',node['node_id'],flush=True)
                break
        time.sleep(.1)
    else:raise RuntimeError('could not inject after fit dispatch')
    if fault.wait(timeout=260):raise RuntimeError('fault CLI failed')
    check('fault')
    (run/'final-raft.json').write_text(json.dumps(status(),indent=2))
finally:
    for p in reversed(children):
        if p.poll() is None:p.terminate()
    for p in children:p.wait(timeout=10)
    for name in ("fault-event.json", "final-raft.json", "matched_resume_evidence.json",
                 "outage.json", "healthy-interval.json", "interrupted-interval.json", "interval.json"):
        if (run/name).is_file():
            sidecar(run/name, metadata)



