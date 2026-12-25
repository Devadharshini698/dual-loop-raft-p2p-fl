"""Stable digests and deterministic selection for native Flower contributions."""
import base64
import hashlib
import struct

import numpy as np


def digest_arrays(arrays):
    h = hashlib.sha256()
    for value in arrays:
        array = np.ascontiguousarray(value, dtype='<f8')
        h.update(str(array.shape).encode('ascii'))
        h.update(array.tobytes())
    return h.hexdigest()


def contribution_record(result, context):
    client = result.metrics.get('contributor_id')
    if not isinstance(client,str) or not client or len(client)>128:
        return None
    if any(result.metrics.get(k)!=v for k,v in context.items()):
        return None
    count = result.num_examples
    if type(count) is not int or not 0<count<2**63:
        return None
    from flwr.common import parameters_to_ndarrays
    arrays = parameters_to_ndarrays(result.parameters)
    if len(arrays)!=2 or any(not np.isfinite(x).all() for x in arrays):
        return None
    h = hashlib.sha256(struct.pack('<Q',count))
    h.update(digest_arrays(arrays).encode('ascii'))
    contribution = h.hexdigest()
    identity = hashlib.sha256(repr((*context.values(),client)).encode()).hexdigest()
    return dict(client=client, contribution_id=identity, digest=contribution, samples=count,
                tensors=[base64.b64encode(t).decode('ascii') for t in result.parameters.tensors])


def deduplicate(results, context, validate_arrays):
    chosen, duplicates = {}, 0
    for proxy,result in results:
        try:
            record = contribution_record(result,context)
            if record is None:
                return None, [], duplicates
            from flwr.common import parameters_to_ndarrays
            validate_arrays(parameters_to_ndarrays(result.parameters))
        except (ValueError,TypeError,OverflowError):
            return None, [], duplicates
        client=record['client']
        if client in chosen:
            previous=chosen[client][1]
            if (previous['digest']!=record['digest']
                    or previous['signature']!=signature(result)):
                return None, [], duplicates
            duplicates+=1
            continue
        record['signature']=signature(result)
        chosen[client]=((proxy,result),record)
    ordered=[chosen[k] for k in sorted(chosen)]
    return [pair for pair,_ in ordered],[r for _,r in ordered],duplicates


def signature(result):
    return tuple(result.metrics.get(k) for k in ('raft_term','raft_leader','raft_voter_id'))
