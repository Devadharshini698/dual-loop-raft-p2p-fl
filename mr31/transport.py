"""Correlate successful sendall frames with origin, immutable receipts and receiver events."""
from collections import Counter
import base64
import json
import struct
from mr3a.plan import digest, need, CLIENTS


def encoded(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def frame(obj):
    b=encoded(obj)
    return struct.pack('!I',len(b))+b


def only(events,name):
    group=[e for e in events if e['event']==name]
    need(len(group)==1,'expected exactly one '+name)
    return group[0]


def validate_view(view,rid,base,member):
    m=view['metrics']
    node=member['client']
    need(node in CLIENTS and view['client']==m['contributor_id']==m['node_id']==m['raft_voter_id']==node,
         'wrong origin')
    need(m['receipt_session']=='healthy' and m['receipt_round']==rid and m['receipt_base']==base,'wrong context')
    need(m['raft_term']>=1 and m['raft_leader'] in CLIENTS and m['raft_boot_id']>=0,'missing Raft status')
    need(member['samples']==90 and member['digest']==digest(struct.pack('<Q',90)+view['model_digest'].encode()),
         'incompatible trained contribution')
    need(member['contribution_id']==digest(repr(('healthy',rid,base,node)).encode()),'invalid contribution id')


def check_frames(actual,expected):
    def sig(route,reply,obj,pid):
        b=frame(obj)
        return route,reply,len(b),digest(b),pid
    need(Counter((e['route'],e['reply'],e['size'],e['frame_sha'],e['pid']) for e in actual)==
         Counter(sig(*x) for x in expected),'missing, duplicate or invalid frame')


def delivery(events,token,route,member,server,relay,refused):
    sub=only(events,'CLIENT_SUBMITTED')
    direct=only(events,'DIRECT_ATTEMPT')
    bad=route!='direct'
    need(direct['blocked']==bad and direct['port']==(refused if bad else 23931),'incorrect injection')
    counts=Counter(e['event'] for e in events if e['event']!='FRAME_SENT')
    required=Counter(CLIENT_SUBMITTED=1,DIRECT_ATTEMPT=1)
    if bad:
        required.update(DIRECT_FAILURE=1)
        failure=only(events,'DIRECT_FAILURE')
        need(failure['error']=='ConnectionRefusedError' and failure['ns']>=direct['ns'],'unexplained direct failure')
        if relay is not None or route=='unavailable':
            required.update(RELAY_ATTEMPT=1)
            attempt=only(events,'RELAY_ATTEMPT')
            need(attempt['port']==23932 and attempt['ns']>=failure['ns'],'relay target')
    if route=='unavailable':
        required.update(RELAY_FAILURE=1)
        need(only(events,'RELAY_FAILURE')['error']=='ConnectionRefusedError','unexplained relay failure')
    if route=='forwarded':
        required.update(RELAY_IN=1)
        need(relay and only(events,'RELAY_IN')['pid']==relay,'relay ingress')
    if route in ('direct','forwarded'):
        required.update(CONTRIBUTION_RECEIVED=1,CONTRIBUTION_VALIDATED=1,CONTRIBUTION_COLLECTED=1)
        stream=[only(events,'CONTRIBUTION_'+k) for k in ('RECEIVED','VALIDATED','COLLECTED')]
        need(all(x['pid']==server and x['route']==route and x['client']==member['client']
                 and x['base']==sub['base'] for x in stream),'wrong authority or route')
        need(stream[0]['seq']<stream[1]['seq']<stream[2]['seq'],'arrival ordering')
        need(all(stream[2][k]==v for k,v in member.items()),'receiver substitution')
    if route=='forwarded' and counts['RELAY_FAILURE']:
        from .late import late
        late(events,token,member,server,relay)
        required.update(RELAY_FAILURE=1)
    need(counts==required,'missing or duplicate delivery evidence')
    need(all(e['token']==token for e in events if e['event']!='FRAME_SENT') and all(sub[k]==v for k,v in member.items()),'wrong token')


def frames(route,body,token,member,origin,server,relay,receipt_pid,rid):
    messages=[]
    for leg,src,dst in [('direct',origin,server),('via_relay',origin,relay),('forwarded',relay,server)]:
        if (route=='direct' and leg=='direct') or (route=='forwarded' and leg!='direct'):
            messages.extend([(leg,False,dict(route=leg,body=body,token=token),src),
                             (leg,True,dict(pending=token),dst)])
    if receipt_pid:
        cid=member['contribution_id']
        messages.extend([('receipt',False,dict(route='receipt',client=member['client'],session='healthy',
                         round=rid,id=cid,digest=member['digest']),receipt_pid),
                         ('receipt',True,dict(state='committed',id=cid,digest=member['digest']),server)])
    return messages


def account(group,expected):
    sent=[e for e in group if e['event']=='FRAME_SENT']
    check_frames(sent,expected)
    sizes=Counter()
    for e in sent:
        sizes['ack' if e['reply'] else e['route']]+=e['size']
    return dict(direct_bytes=sizes['direct'],relay_in_bytes=sizes['via_relay'],
                relay_out_bytes=sizes['forwarded'],ack_bytes=sizes['ack'],control_bytes=sizes['receipt'],
                total_bytes=sum(sizes.values()),frames=len(sent))


def proof(events,view,row,member,route,server,relay,refused,committed):
    rid=view['logical']
    body=dict(metrics=view['metrics'],count=row['samples'],tensors=row['tensors'],version=1)
    token=digest(encoded(body))
    cid=member['contribution_id']
    group=[e for e in events if e.get('token') in (token,cid)]
    if route=='forwarded':
        worker=only(group,'RELAY_IN')
        need(relay and worker['pid'] not in (server,view['pid']),'relay not independent')
        relay=worker['pid']
    delivery(group,token,route,member,server,relay,refused)
    sub=only(group,'CLIENT_SUBMITTED')
    need(sub['boot']==view['boot'] and sub['base']==view['metrics']['receipt_base'],'sender mismatch')
    acks=[e for e in events if e['event']=='RECEIPT_RECONCILED' and e['client']==view['client']]
    need(len(acks)==int(committed),'receipt count')
    if acks:
        need(all(acks[0][k]==v for k,v in member.items()) and acks[0]['base']==sub['base'],'receipt mismatch')
    expect=frames(route,body,token,member,sub['pid'],server,relay,acks[0]['pid'] if acks else None,rid)
    stats=account(group,expect)
    if route=='forwarded' and any(x['event']=='RELAY_FAILURE' for x in group):
        need(committed and not view['replay'] and view['pid']==sub['pid'],'unconfirmed late delivery')
        stats.update(provisional_timeout_ns=only(group,'RELAY_FAILURE')['ns'],provisional_received=False)
    times={k:next((e['ns'] for e in group if e['event']==k),None)
           for k in ('DIRECT_ATTEMPT','DIRECT_FAILURE','RELAY_ATTEMPT','RELAY_IN','CONTRIBUTION_RECEIVED')}
    stats.update(times,token=token,relay_worker=relay if route=='forwarded' else None,receipt_ns=acks[0]['ns'] if acks else None,
                 replay_bytes=stats['total_bytes']-sum(e['size'] for e in group if e.get('route')=='receipt')
                 if view['replay'] else 0)
    if times['CONTRIBUTION_RECEIVED']:
        stats['delivery_ms']=(times['CONTRIBUTION_RECEIVED']-times['DIRECT_ATTEMPT'])/1e6
    if times['DIRECT_FAILURE']:
        stats['refusal_ms']=(times['DIRECT_FAILURE']-times['DIRECT_ATTEMPT'])/1e6
    return stats
