"""Create a separately pinned, prospective test overlay. Never edit MR or v2.1 roots."""
import csv
import difflib
import ast
from zipfile import ZipFile
from mr3a.plan import HOME, BASE, OUT, digest, load, sha, save, index, need
from .peer_probe import GROUP

RESULT=OUT.parent/'mr33'
ROOT=HOME/'work/x33'
STORE=ROOT/'batch'
CONTROL=['C1','C2','C4','C5','C6','C7','C8','C13']
DELIVERY=['D'+str(i) for i in range(1,13) if i!=7]
FORMAL=CONTROL+DELIVERY+['C14','L1','C11','C12','L2','L3','CF3','CF5','CF6']
DEV=['smoke','C1','C4','C6','C13','D3','D5','D9','C14','L1','C11','C12','L2','lost']
PREREQ={'CF3':['C11','MR2-N2'],'CF5':['D6','lost'],'CF6':['L2','MR3-N2'],
        'L3':['L1','MR3-N2'],'C14':['D6','C10'],'D8':['C2']}
LOCK=RESULT/'prospective_review.json'


def matrix():
    with (OUT.parent/'closure_v21c/remaining.csv').open(encoding='utf-8-sig') as f:
        rows={row['id'].replace('Leadership ','L'):row for row in csv.DictReader(f)}
    expected={k for k,r in rows.items() if not k.startswith('MR') and r['one_per_arm']=='N2'}
    need(expected==set(FORMAL)|{'D7'} and len(FORMAL)==len(set(FORMAL))==28,'inventory mismatch')
    return [dict(key=k,question=rows[k]['purpose'],also=['D7'] if k=='C14' else ['CF2'] if k=='C4' else [],
                 mode='N2',seed=42,rounds=5,prerequisites=PREREQ.get(k,[]),gate=gate(k),
                 trigger_round=4 if k in ('CF6','L3') else 2,
                 required=rows[k]['acceptance'],native=True) for k in FORMAL]


def gate(k):
    if k in GROUP:
        return 'leadership'
    if k in ('C14','CF5','lost') or k.startswith('D'):
        return 'delivery'
    return 'boundary'


def replace(s,old,new):
    need(s.count(old)==1,'unrecognized seam '+old)
    return s.replace(old,new)


def controller(s):
    s=replace(s,"if args.study_case in ('C3','C4','C5'):","if args.study_case in ('C3','C4','C5','CF3'):")
    s=replace(s,"if args.study_case == 'MR8'", """if args.study_case in ('L3','CF6'):
                schedule={'2':[1],'4':[1]}
            if args.study_case == 'MR8'""")
    return replace(s,'        execute(args, run, submit)','        from peer_probe import run_controlled\n        run_controlled(globals(),execute,submit)')


def runtime(s):
    s=replace(s,'from .clock import MonotonicClock','from .clock import MonotonicClock\nimport peer_probe')
    s=replace(s,'        self.log.append(LogEntry(self.current_term, value))',
              "        peer_probe.note(self,'before',value)\n        self.log.append(LogEntry(self.current_term, value))")
    s=replace(s,'        self._broadcast_log()', "        peer_probe.note(self,'append',value)\n        self._broadcast_log()")
    s=replace(s,'        super()._become_leader()', "        super()._become_leader()\n        peer_probe.note(self,'election')")
    return replace(s,'        if self.commit_index != before:\n            self._persist()',
        """        if self.commit_index != before:
            self._persist()
            peer_probe.note(self,'commit',self.log[self.commit_index].value)
        peer_probe.minority(self)""")


def transport(s):
    s=replace(s,'from . import journal\n','from . import journal, probes\n')
    s=replace(s,'    port = config[\'authority\']',"""    if probes.deliver(config,body):
        return [], 0, dict(token=token, route='direct', contributor_id=metrics['node_id'])
    return send_original(config,body,metrics,token)


def send_original(config,body,metrics,token):
    from .recovery_study import trigger
    port = config['authority']""")
    s=replace(s,'            return self.lookup(message)',"""            reply=self.lookup(message)
            if probes.drop(self.config,message,reply):
                return None
            return reply""")
    for reason in ('closed round or invalid route','context mismatch','conflicting contribution'):
        value=f"raise ValueError('{reason}')"
        s=replace(s,value,f"probes.reject(message,'{reason}')")
    return s


def server(s):
    s=replace(s,'from . import journal\n','from . import journal, probes\n')
    s=replace(s,'            trigger(self.study,point,context[\'receipt_round\'])',
        """            probes.boundary(self,point,context['receipt_round'])
            trigger(self.study,point,context['receipt_round'])""")
    s=replace(s,'    configure_delivery(strategy, run, committer, checkpoint)',
        """    configure_delivery(strategy, run, committer, checkpoint)
    probes.boundary(strategy,'restarted',strategy.round_offset)""")
    s=replace(s,'duplicates = deduplicate(results,context,self.checkpoint._validate)',
              'duplicates = probes.dedup(deduplicate,results,context,self.checkpoint._validate)')
    return s


def files():
    parent=load(OUT/'freeze.json')
    need(sha(OUT/'source.zip')==parent['source'],'parent source')
    patch=[]
    revised={}
    with ZipFile(OUT/'source.zip') as z:
        for k,h in parent['runtime'].items():
            data=z.read(k)
            need(digest(data)==h,'parent bytes')
            old=data.decode('utf-8-sig').replace('\r\n','\n')
            new=adapt(k,old)
            if old!=new:
                patch.extend(difflib.unified_diff(old.splitlines(),new.splitlines(),'mr3/'+k,'x33/'+k,lineterm=''))
                data=new.encode()
            revised[k]=data
    for k in ['peer_probe.py','flowerapp/dual_loop_flower/probes.py']:
        revised[k]=(HOME/'mr33'/k.split('/')[-1]).read_bytes()
    for k,data in revised.items():
        if k.endswith('.py'):
            tree=ast.parse(data,k)
            if digest(data)!=parent['runtime'].get(k):
                need(all(x.end_lineno-x.lineno+1<45 for x in ast.walk(tree)
                         if isinstance(x,(ast.FunctionDef,ast.AsyncFunctionDef))),'function budget '+k)
    return revised,'\n'.join(patch)+'\n'


def adapt(k,s):
    if k=='run_revision11_8b.py':
        s=replace(s,'choices=["smoke",*[f"MR{i}" for i in range(9)],"C1","C2","C3","C4","C5","C6","C7","C8","C9","C10","C13"]',
                  'choices='+repr(sorted(set(FORMAL+DEV))))
        return replace(s,'if args.case.startswith("C") and args.case not in record:',
                       'if args.case in '+repr(CONTROL+['D8','C14'])+' and args.case not in record:')
    if k=='study118b.py':
        return replace(s,"if args.study_case != 'MR8' and not args.study_case.startswith('C'):",
                       "if args.study_case not in ('C1','C2','C6','C7','C8','C13','C14','D8'):")
    if k.endswith('/contribution_transport.py'):
        return replace(s,'    if port == authority_port:',"""    from . import journal
    journal.emit("RELAY_BOOT",0)
    if port == authority_port:""")
    if k.endswith('/recovery_study.py'):
        return replace(s,'        reply=exchange(config["authority"],request)',"""        try:
            reply=exchange(config["authority"],request)
        except EOFError:
            from .probes import lost
            lost(config,request)
            raise""")
    adapters={'run_loopback_flower_resume.py':controller,'physical_testbed/runtime.py':runtime,
              'flowerapp/dual_loop_flower/native_delivery.py':transport,'flowerapp/dual_loop_flower/server_app.py':server}
    return adapters[k](s) if k in adapters else s


def budgets():
    files=list(HOME.glob('src/**/*.py'))
    need(files and max(len(p.read_bytes().splitlines()) for p in files)<250,'module limit')
    functions=[n.end_lineno-n.lineno+1 for p in files for n in ast.walk(ast.parse(p.read_bytes()))
               if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))]
    need(max(functions)<45,'function limit')
    print(len(files),'src modules, max LOC',max(len(p.read_bytes().splitlines()) for p in files),
          'max function',max(functions))


def inputs():
    paths=[*HOME.glob('mr33/*.py'),HOME/'run_remaining.ps1',*HOME.glob('tests/**/*.py'),
           HOME/'pytest_118b.ini',HOME/'pytest.ini',*HOME.glob('src/**/*.py'),RESULT/'remaining.json',
           RESULT/'audit.json',RESULT/'overlay.diff',OUT.parent/'closure_v21c/remaining.csv']
    return index(paths,HOME)


def frozen():
    f=load(LOCK)
    from mr32.continuation import LOCK as amendment
    need(f['prior']==sha(amendment) and f['source_zip']==sha(OUT/'source.zip'),'wrong parent archive')
    need(f['inputs']==inputs() and f['formal']==matrix() and f['development']==DEV,'prospective input drift')
    data,diff=files()
    need(f['source']=={k:digest(v) for k,v in data.items()},'overlay drift')
    need((RESULT/'overlay.diff').read_text(encoding='utf8')==diff,'patch mismatch')
    need(index([ROOT/k for k in data],ROOT)==f['source'],'source changed')
    active=[*ROOT.glob('*.py'),*(ROOT/'physical_testbed').rglob('*.py'),
            *(ROOT/'flowerapp').rglob('*.py'),*(ROOT/'src').rglob('*.py')]
    need({p.relative_to(ROOT).as_posix() for p in active}=={k for k in data if k.endswith('.py')},'extra modules')
    return sha(LOCK)


def prepare():
    from mr32.continuation import frozen as prior
    parent=prior()
    data,diff=files()
    ROOT.mkdir()
    STORE.mkdir()
    for k,v in data.items():
        dest=ROOT/k
        dest.parent.mkdir(exist_ok=True,parents=True)
        with dest.open('xb') as out:
            out.write(v)
    with (RESULT/'overlay.diff').open('x',encoding='utf8') as f:
        f.write(diff)
    save(RESULT/'remaining.json',matrix())
    save(LOCK,dict(prior=parent,source=index([ROOT/k for k in data],ROOT),inputs=inputs(),
                   development=DEV,formal=matrix(),source_zip=sha(OUT/'source.zip')))
    print(frozen())


if __name__=='__main__':
    prepare()
