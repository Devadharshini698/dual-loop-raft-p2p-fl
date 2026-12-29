"""Run with the project interpreter from the repository root."""
import sys, importlib.util, unittest
from pathlib import Path
from types import SimpleNamespace as Obj
import numpy as np

sys.path.insert(0,str(Path.cwd()/'flowerapp'))
from dual_loop_flower import native_delivery as d


class Delivery(unittest.TestCase):
    def setUp(self):
        self.server = d.Collector(0,0,'',0)
        self.addCleanup(self.server.endpoint.server_close)
        self.addCleanup(self.server.endpoint.shutdown)
        self.context = dict(receipt_session='test',receipt_round=1,receipt_base='base')
        self.server.begin(self.context)
        self.metrics = dict(self.context,node_id='node1',contributor_id='node1')
        self.config = dict(self.server.config,authority=self.server.endpoint.server_address[1])

    def test_direct(self):
        arrays = [np.ones((6,3)),np.zeros(3)]
        empty,count,metrics = d.deliver(arrays,90,self.metrics,self.config)
        self.assertEqual((empty,count),([],0))
        ctrl = Obj(parameters=Obj(tensors=[]),num_examples=0,metrics=metrics)
        results = self.server.collect([(None,ctrl)])
        self.assertEqual(results[0][1].num_examples,90)
        self.assertEqual(results[0][1].parameters.tensors,d.ndarrays_to_parameters(arrays).tensors)

    def test_stale(self):
        self.metrics.update(receipt_round=2)
        with self.assertRaises(ValueError):
            self.server.receive(dict(route='direct',body=dict(metrics=self.metrics)))

    def test_ordinary_payload(self):
        with self.assertRaises(ValueError):
            self.server.collect([(None,Obj(parameters=Obj(tensors=[b'unexpected'])))])

    def test_receipt(self):
        row = dict(client='node1',contribution_id='abc',digest='x')
        checkpoint = Obj(load_receipts=lambda r:[row])
        d.verify_completed(checkpoint,self.context,[row])
        with self.assertRaises(ValueError):
            d.verify_completed(checkpoint,self.context,[dict(row,digest='y')])


if __name__ == '__main__':
    unittest.main()



import pytest
import socket
import struct
from dual_loop_flower.contribution_transport import receive


@pytest.mark.parametrize("bad", [0,-1,True,1.1])
def test_counts(bad):
    with pytest.raises(ValueError):
        d.validate(dict(metrics=dict(node_id="node1"),count=bad),6)


@pytest.mark.parametrize("data", [b'{"x":1,"x":2}',b'[]',b'invalid'])
def test_invalid_frame(data):
    a,b=socket.socketpair()
    with a,b:
        a.sendall(struct.pack("!I",len(data))+data)
        with pytest.raises(ValueError):
            receive(b)


@pytest.mark.parametrize("size,error", [(99999999, ValueError),(50,EOFError)])
def test_frame_bounds(size,error):
    a,b=socket.socketpair()
    with a,b:
        a.sendall(struct.pack("!I",size))
        a.shutdown(socket.SHUT_WR)
        with pytest.raises(error):
            receive(b)


@pytest.mark.parametrize("field", ["receipt_round","receipt_base","receipt_session","node_id","token",
                                   "route","count","shape","nan","deadline","closed"])
def test_invalid_delivery(field):
    server = d.Collector(0,0,"",0)
    try:
        context=dict(receipt_session="s",receipt_round=1,receipt_base="b")
        server.begin(context)
        metrics=dict(context,node_id="node1",contributor_id="node1")
        arrays=[np.ones((5 if field=="shape" else 6,3)),np.zeros(3)]
        if field=="nan":
            arrays[1][0]=np.nan
        if field in metrics:
            metrics[field]="wrong"
        body=dict(metrics=metrics,version=1,count=0 if field=="count" else 90,
                  tensors=[d.base64.b64encode(t).decode() for t in d.ndarrays_to_parameters(arrays).tensors])
        msg=dict(route="via_relay" if field=="route" else "direct",body=body,
                 token="wrong" if field=="token" else d.fingerprint(body))
        if field=="deadline":
            server.deadline=0
        if field=="closed":
            server.collect([])
        with pytest.raises(ValueError):
            server.receive(msg)
    finally:
        server.close()


@pytest.mark.parametrize("fault", ["lost", "race"])
def test_duplicate_socket_delivery(fault):
    import subprocess
    import time
    from dual_loop_flower.receipts import deduplicate, digest_arrays
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port = sock.getsockname()[1]
    server = d.Collector(0,port,"",0)
    authority = server.endpoint.server_address[1]
    server.fault = fault
    ctx = dict(receipt_session="s", receipt_round=1,
               receipt_base=digest_arrays([np.zeros((6,3)), np.zeros(3)]))
    server.begin(ctx)
    code = "from contribution_transport import run_relay; run_relay(%d,%d)" % (port,authority)
    relay = subprocess.Popen([sys.executable,"-c",code],cwd="flowerapp/dual_loop_flower")
    try:
        for _ in range(100):
            try:
                with socket.create_connection(("127.0.0.1",port),0.1):
                    break
            except OSError:
                time.sleep(.02)
        controls=[]
        for i in range(1,6):
            client=f"node{i}"
            metrics=dict(ctx,node_id=client,contributor_id=client,raft_term=1,
                         raft_leader="node2",raft_voter_id=client)
            arrays=[np.full((6,3),float(i)),np.zeros(3)]
            empty,count,control=d.deliver(arrays,90,metrics,dict(server.config,authority=authority))
            controls.append((None,Obj(parameters=Obj(tensors=empty),num_examples=count,metrics=control)))
        arrivals=server.collect(controls)
        assert len(arrivals)==6
        selected,rows,duplicates=deduplicate(arrivals,ctx,lambda a: None)
        assert len(selected)==5 and duplicates==1
        assert {r["client"] for r in rows}=={f"node{i}" for i in range(1,6)}
    finally:
        relay.terminate()
        relay.wait(timeout=10)
        server.close()
