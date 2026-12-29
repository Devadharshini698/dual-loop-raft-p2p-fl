"""Development transport checks using real application frames and the 11.8A collector."""
from concurrent.futures import ThreadPoolExecutor
import base64
import json
from pathlib import Path

import numpy as np
from flwr.common import ndarrays_to_parameters
from types import SimpleNamespace

from flowerapp.dual_loop_flower.native_delivery import Collector,fingerprint
from flowerapp.dual_loop_flower.contribution_transport import exchange
from flowerapp.dual_loop_flower.receipts import deduplicate


def message(context, route, value=1.):
    metrics=dict(context,contributor_id="node1",node_id="node1",
                 raft_term=1,raft_leader="node3",raft_voter_id="node1")
    params=ndarrays_to_parameters([np.full((6,3),value),np.zeros(3)])
    body=dict(metrics=metrics,version=1,count=90,
              tensors=[base64.b64encode(t).decode() for t in params.tensors])
    return dict(body=body,route=route,token=fingerprint(body))


def attempt(port,msg):
    try:
        return exchange(port,msg)
    except EOFError:
        return "closed_without_ack"


def trial(case):
    collector=Collector(0,23932,"",0)
    port=collector.endpoint.server_address[1]
    context=dict(receipt_session="development",receipt_round=2,receipt_base="base")
    collector.begin(context)
    direct=message(context,"direct")
    forwarded=message(context,"forwarded")
    pair=[direct,forwarded] if case!="D2" else [forwarded,direct]
    invalid={"D10":{"receipt_round":1},"D11":{"receipt_session":"old"},"D12":{"receipt_base":"wrong"}}
    if case in invalid:
        pair[1]=message({**context,**invalid[case]},"forwarded")
    if case=="D9":
        pair[1]=message(context,"forwarded",2.)
    try:
        with ThreadPoolExecutor(2) as pool:
            if case=="D3":
                responses=list(pool.map(lambda m:attempt(port,m),pair))
            else:
                responses=[attempt(port,m) for m in pair[:1 if case=="D4" else 2]]
        control=SimpleNamespace(parameters=SimpleNamespace(tensors=[]),num_examples=0,
                                metrics=dict(token=direct["token"],contributor_id="node1"))
        accepted=collector.collect([(None,control)])
        if case=="D4":
            responses.append(attempt(port,forwarded))
        _,rows,duplicates=deduplicate(accepted,context,lambda arrays:None)
        assert len(rows)==1 and duplicates==int(case in ("D1","D2","D3"))
        assert (responses[1]=="closed_without_ack")==bool(not duplicates)
        return dict(case=case,responses=responses,accepted_frames=len(accepted),
                    duplicates=duplicates,unique=len(rows))
    finally:
        collector.close()


if __name__=="__main__":
    trials=[trial("D"+str(i)) for i in (1,2,3,4,9,10,11,12)]
    with Path("results/revision11/11_8b/transport_development.json").open("x") as output:
        json.dump(trials,output,indent=2)
