"""Negative controls derived from sealed MR3-N2. Mutations are memory-only."""
import pytest
from mr31.review import A,load,original_proof,K,F
from mr31.transport import proof,only
from mr31.verify import validate_counts
from mr31.continuation import KEYS,b
from mr3a.verify import read


def evidence():
    rows=load(A/'reassessment.json')['events']
    view=only(rows,'FIT_VIEW')
    sub=only(rows,'CLIENT_SUBMITTED')
    meta=load(F/K/'result.json')
    row=load(b.ROOT/'work'/meta['run']/'clients/node1/2.json')
    fields={k:sub[k] for k in ('client','samples','contribution_id','digest')}
    return [rows,view,row,fields,'forwarded',51972,37716,only(rows,'DIRECT_ATTEMPT')['port'],True]


def test_sealed_timeout():
    args=evidence()
    with pytest.raises(ValueError,match='missing or duplicate delivery evidence'):
        original_proof(*args)
    result=proof(*args)
    assert result['provisional_received'] is False and result['frames']==6
    assert result['provisional_timeout_ns']==1344103656000000
    assert result['relay_worker']==51988


@pytest.mark.parametrize('mutation',[
    'remove_ingress','duplicate_timeout','duplicate_delivery','missing_receipt','wrong_sender','wrong_pid',
    'wrong_token','wrong_round','replay','wrong_route','no_forward','early_response','wrong_error',
    'wrong_client','wrong_boot','wrong_sequence','late_validation','missing_ack_frame','uncommitted'])
def test_reject_mutated_late_delivery(mutation):
    a=evidence()
    rows=a[0]
    event=lambda k:only(rows,k)
    timeout=event('RELAY_FAILURE')
    if mutation=='remove_ingress': rows.remove(event('RELAY_IN'))
    if mutation=='duplicate_timeout': rows.append(timeout.copy())
    if mutation=='duplicate_delivery': rows.append(event('CONTRIBUTION_RECEIVED').copy())
    if mutation=='missing_receipt': rows.remove(event('RECEIPT_RECONCILED'))
    if mutation=='wrong_sender': timeout['pid']=999
    if mutation=='wrong_pid': event('CONTRIBUTION_VALIDATED')['pid']=123
    if mutation=='wrong_token': event('CONTRIBUTION_COLLECTED')['token']='wrong'
    if mutation=='wrong_round': timeout['logical']=3
    if mutation=='replay': a[1]['replay']=True
    if mutation=='wrong_route': event('CONTRIBUTION_RECEIVED')['route']='direct'
    if mutation=='no_forward': rows.remove(next(x for x in rows if x.get('route')=='forwarded' and x.get('reply') is False))
    if mutation=='early_response': timeout['ns']=10**18
    if mutation=='wrong_error': timeout['error']='ConnectionResetError'
    if mutation=='wrong_client': event('CLIENT_SUBMITTED')['client']='node3'
    if mutation=='wrong_boot': timeout['boot']='other'
    if mutation=='wrong_sequence': timeout['seq']=2
    if mutation=='late_validation': event('CONTRIBUTION_VALIDATED')['seq']=200
    if mutation=='missing_ack_frame': rows.remove(next(x for x in rows if x.get('reply')))
    if mutation=='uncommitted': a[-1]=False
    with pytest.raises(ValueError):
        proof(*a)


def test_duplicate_application():
    items=load(A/'reassessment.json')['report']['items']
    ev=read(F/K/'events',K,load(F/K/'result.json')['attempt'])
    validate_counts(b.PLANS[K],ev,items,10)
    extra=next(x for x in ev if x['event']=='CHECKPOINT_PERSISTED')
    with pytest.raises(ValueError,match='logical count'):
        validate_counts(b.PLANS[K],ev+[extra],items,10)


def test_suffix_only():
    assert KEYS==[f'MR{i}-N{j}' for i in range(4,9) for j in (1,2)]
    assert not set(KEYS).intersection(list(b.PLANS)[:7])
