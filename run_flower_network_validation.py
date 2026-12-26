"""Flower SDK training over measured loopback UDP datagrams, with simulated control faults."""
import io
import socket
import numpy as np
from flwr.common import ndarrays_to_parameters, parameters_to_ndarrays
from flwr.common.serde import parameters_to_proto, parameters_from_proto
from flwr.proto.transport_pb2 import Parameters
from src.fl.p2p_fl_task import P2PFLTask, make_non_iid_shards, flower_runtime_status
from src.ml.confidence_alarm import ConfidenceAlarm
from src.ml.compact_encoder import pack, unpack, pack_exact, unpack_exact
from src.evaluation import fit_model
from src.evaluation_protocol import protocol_training
from src.fault_stream import stream
from src.rare_guard import sustained_alarm
from src.partition_guard import checked_alarm,adaptive_fused_alarm
from src.matched_metrics import detector_metrics
from run_partition_study import configure
from run_matched_study import save


def exchange(tx,rx,data):
    tx.sendto(data,rx.getsockname())
    return rx.recvfrom(65535)[0]


def app_message(tx,rx,arrays):
    data=parameters_to_proto(ndarrays_to_parameters(arrays)).SerializeToString()
    got=Parameters.FromString(exchange(tx,rx,data))
    return parameters_to_ndarrays(parameters_from_proto(got)),len(data)+28


def raw(w):
    return b''.join(a.astype('<f8').tobytes() for a in w.values())


def restore(data,w):
    stream=io.BytesIO(data)
    return {k:np.frombuffer(stream.read(a.size*8),'<f8').reshape(a.shape) for k,a in w.items()}


def evaluate(seed,mode,calibrator=None,case_override=None, raw_alarm=False, setup=None, compound="adaptive"):
    if calibrator is not None:
        calibrator.check_holdout(seed)
    case=case_override or ('Crash during partition','Restart during partition','Lossy alternate path')[seed%3]
    samples,_,_,states=stream(seed,'custom',guarded=True,plan=setup or (lambda n:configure(n,seed,case)))
    model=fit_model(*protocol_training()[:2], 17, 2, protocol_training()[2])
    task=P2PFLTask(*make_non_iid_shards(seed=seed))
    w=model.get_encoder_weights()
    traffic=0
    curve=[]
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as server, socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as client:
        for sock in (server,client):
            sock.bind(('127.0.0.1',0))
            sock.settimeout(2)
        for _ in range(5):
            updates=[]
            for peer in task.clients.values():
                for tx,rx in ((server,client),(client,server)):
                    data={'original':raw,'lossless':pack_exact,'int16':pack}[mode](w)
                    got=exchange(tx,rx,data)
                    w=restore(got,w) if mode=='original' else (unpack_exact if mode=='lossless' else unpack)(got)
                    traffic+=len(got)+28
                params,size=app_message(server,client,task.parameters)
                updated,count,_=peer.fit(params,{})
                params,size2=app_message(client,server,updated)
                updates.append((params,count))
                traffic+=size+size2
            task._apply_updates(updates)
            curve.append(task.accuracy())
    model.set_encoder_weights(w)
    p=np.array([model.predict_proba(s['vector'])[1] for s in samples])
    alarm_scores=p
    if calibrator is not None:
        p=calibrator(p,samples)
    flags=list(adaptive_fused_alarm(samples,checked_alarm(samples,sustained_alarm(samples,(alarm_scores if raw_alarm else p)>=.60))))
    if raw_alarm:
        monitor=ConfidenceAlarm(calibrator, compound=compound)
        observed=[monitor.observe(score,s) for score,s in zip(alarm_scores,samples,strict=True)]
        flags=[v['active'] for v in observed]
        p=np.array([v['confidence'] for v in observed])
    y=np.array([state == 1 for state in states])[40:]
    p=p[40:]
    metrics=detector_metrics(y,flags[40:])
    gap=0.
    for i in range(10):
        mask=np.minimum((p*10).astype(int),9)==i
        if mask.any():
            gap+=mask.mean()*abs(p[mask].mean()-y[mask].mean())
    return dict(seed=seed,mode=mode,accuracy=task.test_accuracy(),validation_curve=curve,bytes=traffic,
                calibration_seeds=sorted(calibrator.fit_seeds) if calibrator is not None else [],
                control_case=case if setup is None else setup.__module__ + "." + setup.__qualname__,
                raw_alarm=raw_alarm,alarm_mode=compound,
                false_ms=int(np.sum(np.array(flags[40:]) & ~y))*100, brier=float(np.mean((p-y)**2)),ece=gap,miss=metrics['missed_crashes'],
                hits=len(metrics['detection_ms']),mistakes=metrics['mistakes'], delays=metrics['detection_ms'])


if __name__=='__main__':
    assert flower_runtime_status()['backend']=='flower'
    rows=[evaluate(s,m) for s in range(96300,96330) for m in ('original','lossless','int16')]
    save('flower_network_validation.json',rows)
    for mode in ('original','lossless','int16'):
        r=[x for x in rows if x['mode']==mode]
        print(mode,[np.mean([x[k] for x in r]) for k in ('accuracy','bytes','brier','ece')],
              [sum(x[k] for x in r) for k in ('hits','miss','mistakes')])
