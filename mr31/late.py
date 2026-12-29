"""A provisional response timeout is distinct from a missing authority delivery."""
from mr3a.transport import only, need


def late(events,token,member,server,relay):
    sub=only(events,'CLIENT_SUBMITTED')
    timeout=only(events,'RELAY_FAILURE')
    ingress=only(events,'RELAY_IN')
    receive=only(events,'CONTRIBUTION_RECEIVED')
    def send(leg,reply,pid):
        x=only([e for e in events if e.get('route')==leg and e.get('reply') is reply],'FRAME_SENT')
        need(x['pid']==pid and x['token']==token,'wrong sender or token')
        return x
    client=send('via_relay',False,sub['pid'])
    forward=send('forwarded',False,relay)
    authority=send('forwarded',True,server)
    response=send('via_relay',True,relay)
    need(len({server,relay,sub['pid']})==3 and timeout['error']=='TimeoutError','not an independent late relay')
    need(all(e['logical']==sub['logical'] and e['attempt']==sub['attempt'] for e in events),'wrong scope')
    outgoing=[sub,only(events,'DIRECT_ATTEMPT'),only(events,'DIRECT_FAILURE'),
              only(events,'RELAY_ATTEMPT'),client,timeout]
    need(all((e['boot'],e['pid'],e['role'])==(sub['boot'],sub['pid'],'client') for e in outgoing),'wrong origin')
    need(all(a['seq']<b['seq'] and a['ns']<=b['ns'] for a,b in zip(outgoing,outgoing[1:])),'sender order')
    need(ingress['boot']==forward['boot']==response['boot'] and ingress['seq']<forward['seq']<response['seq'],
         'relay order')
    need(receive['boot']==authority['boot'] and receive['seq']<authority['seq'],'authority order')
    need(client['ns']<=ingress['ns']<timeout['ns']<forward['ns']<=receive['ns']<=authority['ns']<=response['ns'],
         'late response chronology not proven')
    need(sub['client']==member['client'] and sub['local']==timeout['local'],'wrong client or local round')
    return timeout['ns']

