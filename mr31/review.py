"""Reassess sealed inputs offline, never launch workers or write to old evidence."""
import sqlite3
from collections import Counter
from unittest.mock import patch
from mr3a import batch as b
from mr3a.plan import load,need,sha,save,OUT,ROOT
from mr3a.verify import read,subset,proof as original_proof
from mr3a.assessment import inspect as original
from .assessment import inspect
from .reconstruct import independent

A=OUT.parent/'mr31'
F=b.DATA/'formal'
K='MR3-N2'
PIN='15419a1f9169a42ee51c57301dc715c8f782f66a9aa497837c1a56965623ddee'
BASE='d1d85fd3ac24f7ad30b8efa1db065f9be123975b9d91fd62e8daf378d4f62a63'
QUAL='08dbf9b96937e1e217bfda9abec9831a2d7581713a1ed1524953266ae91bd203'


def observation():
    d=F/K
    r=load(d/'result.json')
    events=read(d/'events',K,r['attempt'])
    failure,=subset(events,'RELAY_FAILURE')
    sub,=[e for e in subset(events,'CLIENT_SUBMITTED') if e['token']==failure['token']]
    selected=[x for x in events if x['logical']==2 and (x.get('token') in
              (sub['token'],sub['contribution_id']) or x.get('client')=='node1' or
              x['event'] in ('CHECKPOINT_PERSISTED','MEMBERSHIP_SELECTED','RAFT_AUTHORIZATION_CONFIRMED'))]
    return sorted(selected,key=lambda e:e['utc'])


def replay(r,ref):
    raw=ROOT/r['raw']
    run=ROOT/'work'/r['run']
    need((run/'healthy.db-wal').stat().st_size==0,'must preserve WAL')
    connect=sqlite3.connect
    def immutable(path,**kw):
        need(path.endswith('?mode=ro') and kw['uri'],'read-only audit expected')
        return connect(path+'&immutable=1',**kw)
    args=(r,b.PLANS[K],F/K,raw,run,ref)
    with patch.object(sqlite3,'connect',immutable):
        try:
            original(*args)
        except ValueError as error:
            need(str(error)=='missing or duplicate delivery evidence','unrelated failure')
        else:
            raise ValueError('original failure not reproduced')
        return inspect(*args)


def review():
    need(b.check()==BASE and sha(F/K/'terminal.json')==PIN,'wrong evidence')
    rows=b.history(F,list(b.PLANS))
    need(len(rows)>=7 and b.accepted(rows[:6])==6,'prior slots')
    r,old=rows[6]
    need(r['key']==K and old is None and r['state']=='failed_verification' and r['closed'] and
         r['exit']==0 and r['snapshot'],'unexpected original result')
    b.cleanup(F/K,0)
    v=replay(r,rows[0][1])
    affected=[x for x in v['items'] if 'provisional_timeout_ns' in x]
    need(len(affected)==1 and affected[0]['logical']==2 and affected[0]['client']=='node1','wrong exception')
    return dict(terminal=PIN,original=r['state'],state='reassessed_completed_with_provisional_timeout',
                events=observation(),report=v,independent=independent())


if __name__=='__main__':
    result=review()
    save(A/'reassessment.json',result)
    print(sha(A/'reassessment.json'))
