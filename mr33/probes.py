"""Prospective application probes. Packaged only in the isolated research build."""
import base64
import copy
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from . import journal
from .contribution_transport import exchange


def frame(body, route):
    from .native_delivery import fingerprint
    return dict(route=route, body=body, token=fingerprint(body))


def send_pair(case, port, relay, body):
    direct, via = frame(body,'direct'),frame(body,'via_relay')
    def send(pair):
        target,msg=pair
        journal.emit('D_SEND',2,route=msg['route'],token=msg['token'])
        response=exchange(target,msg)
        if response!=dict(pending=msg['token']):
            raise ValueError('unexpected response')
        journal.emit('D_REPLY',2,route=msg['route'],token=msg['token'])
        return response
    pair=[(port,direct),(relay,via)]
    if case=='D3':
        barrier=threading.Barrier(2,timeout=3)
        def concurrent(item):
            barrier.wait()
            return send(item)
        with ThreadPoolExecutor(2) as pool:
            return list(pool.map(concurrent,pair))[0]
    if case=='D2':
        pair.reverse()
    return [send(x) for x in pair][0]


def challenge(port,body,case):
    msg=frame(body,'direct')
    journal.emit('D_CHALLENGE',2,case=case,token=msg['token'])
    try:
        reply=exchange(port,msg)
    except EOFError:
        journal.emit('D_CLOSED',2,case=case,token=msg['token'])
        return
    raise ValueError(f'unexpected second response {reply}')


def invalid(case,body,root):
    other=copy.deepcopy(body)
    if case=='D9':
        raw=bytearray(base64.b64decode(other['tensors'][0]))
        raw[-8]^=1
        other['tensors'][0]=base64.b64encode(raw).decode()
    elif case=='D10':
        return json.loads((root/'prior-body.json').read_text())
    elif case=='D11':
        other['metrics']['receipt_session']='previous'
    elif case=='D12':
        other['metrics']['receipt_base']='0'*64
    else:
        raise ValueError('unknown challenge')
    return other


def deliver(config,body):
    m=body['metrics']
    if m['node_id']!='node1' or not config.get('study_dir'):
        return False
    case=config['study']
    root=Path(config['study_dir'])
    rid=m['receipt_round']
    if (case=='D10' and rid==1) or (case in ('D4','D5','D6','C14','CF5') and rid==2):
        with (root/('prior-body.json' if rid==1 else 'saved-body.json')).open('x') as f:
            json.dump(body,f)
            f.flush()
            os.fsync(f.fileno())
    if rid!=2 or case not in ['D1','D2','D3','D9','D10','D11','D12','D8']:
        return False
    port=config['authority']
    if case in ['D1','D2','D3']:
        send_pair(case,port,config['relay'],body)
    else:
        msg=frame(body,'direct')
        if exchange(port,msg)!=dict(pending=msg['token']):
            raise ValueError('no provisional acknowledgement')
        if case=='D8':
            from .recovery_study import trigger
            trigger(config,'D8',rid,'node1')
        else:
            challenge(port,invalid(case,body,root),case)
    return True


def reject(message, reason):
    journal.emit('D_REJECTED',2,token=message.get('token'),reason=reason)
    raise ValueError(reason)


def dedup(original,results,context,validate):
    accepted,rows,duplicates=original(results,context,validate)
    journal.emit('DEDUPLICATED',context['receipt_round'],duplicates=duplicates,unique=len(rows))
    return accepted,rows,duplicates


def boundary(strategy,point,rid):
    if not strategy.study:
        return
    case=strategy.study['study']
    root=Path(strategy.study['study_dir'])
    if rid==2 and (case,point) in [('D4','C6'),('D5','C7'),('D6','C10'),('C14','restarted')]:
        challenge(strategy.collector.config['authority'],json.loads((root/'saved-body.json').read_text()),case)
    if case=='C14' and point=='C10':
        from .recovery_study import trigger
        trigger(strategy.study,case,rid)
    if case in ('L2','CF6') and point=='C8' and rid==(4 if case=='CF6' else 2):
        journal.emit('QUORUM_REQUEST',rid)
        (root/'halt-followers').touch(exist_ok=False)
        end=time.monotonic()+15
        while not (root/'minority').exists():
            if time.monotonic()>end:
                raise TimeoutError('no minority confirmation')
            threading.Event().wait(.02)
        journal.emit('MINORITY_RELEASE',rid)


def drop(config,request,reply):
    if config.get('study') not in ('lost','CF5') or request['client']!='node1' or request['round']!=2:
        return False
    if reply.get('state')!='committed':
        raise ValueError('not durable')
    try:
        (Path(config['study_dir'])/'dropped').touch(exist_ok=False)
    except FileExistsError:
        return False
    journal.emit('DURABLE_REPLY_DROPPED',2,identity=request['id'],digest=request['digest'])
    return True


def lost(config,request):
    if config['study'] not in ('lost','CF5') or request['client']!='node1' or request['round']!=2:
        raise EOFError('unexpected lost receipt')
    journal.emit('RECEIPT_EOF',2,identity=request['id'],digest=request['digest'])
    if config['study']=='CF5':
        root=Path(config['study_dir'])
        challenge(config['authority'],json.loads((root/'saved-body.json').read_text()),'CF5')
