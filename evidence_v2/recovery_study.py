"""Optional local experiment hooks. All files are scoped to a fresh trial."""
import base64
import json
import os
from pathlib import Path
import time
import uuid
from types import SimpleNamespace

from flwr.common import Parameters, parameters_to_ndarrays
from .receipts import contribution_record, digest_arrays

from .journal import BOOT, emit, member


def trigger(config, point, rid, client=None):
    if config.get("study") != point or rid != 2 or client not in (None,"node1"):
        return
    marker = Path(config["study_dir"])/f"{point}.json"
    try:
        with marker.open("x") as out:
            json.dump(dict(pid=os.getpid(), boot=BOOT, point=point, round=rid,
                           client=client, session="healthy", ns=time.monotonic_ns()),out)
            out.flush()
            os.fsync(out.fileno())
    except FileExistsError:
        return
    emit("CRASH_INJECTION_ARMED",rid,point=point,client=client)
    os._exit(86)


def location(config, node, rid):
    if not node.startswith("node") or not node[4:].isdigit():
        raise ValueError("invalid client")
    path=Path(config["study_dir"])/"clients"/node
    path.mkdir(parents=True,exist_ok=True)
    return path/f"{int(rid)}.json"


def store(path, record):
    temp=path.with_suffix("."+uuid.uuid4().hex)
    with temp.open("x") as out:
        json.dump(record,out)
        out.flush()
        os.fsync(out.fileno())
    os.replace(temp,path)


def training_context(config):
    return {k:config.get(k) for k in ("learning_rate","local_epochs","study_seed")}


def remember(config, metrics, params, count):
    ctx={k:config[k] for k in ("receipt_session","receipt_round","receipt_base")}
    row=contribution_record(SimpleNamespace(metrics=metrics,parameters=params,num_examples=count),ctx)
    if row is None:
        raise ValueError("invalid submission")
    path=location(config,row["client"],ctx["receipt_round"])
    if path.exists():
        old=json.loads(path.read_text())
        if old["digest"]!=row["digest"] or old["contribution_id"]!=row["contribution_id"]:
            raise ValueError("submission conflict")
        return
    store(path,dict(**row,**ctx,training=training_context(config),state="pending"))
    trigger(config,"C1",ctx["receipt_round"],row["client"])


def replay(config, node, parameters):
    path=location(config,node,config["receipt_round"])
    if not path.exists():
        return None
    row=json.loads(path.read_text())
    if (row["client"]!=node or row["receipt_session"]!=config["receipt_session"]
            or row["receipt_round"]!=config["receipt_round"]
            or row["receipt_base"]!=digest_arrays(parameters)
            or row["receipt_base"]!=config["receipt_base"]):
        raise ValueError("incompatible retained submission")
    if row.get("training") != training_context(config):
        raise ValueError("incompatible retained training context")
    print("REPLAY_ORIGINAL",node,row["receipt_round"],row["contribution_id"],row["digest"],os.getpid(),flush=True)
    tensors=[base64.b64decode(t,validate=True) for t in row["tensors"]]
    return parameters_to_ndarrays(Parameters(tensors=tensors,tensor_type="numpy.ndarray"))


def reconcile(config, node):
    from .contribution_transport import exchange
    directory=location(config,node,config["receipt_round"]).parent
    for path in directory.glob("*.json"):
        row=json.loads(path.read_text())
        if row["client"]!=node or row["receipt_session"]!=config["session"]:
            raise ValueError("wrong client journal")
        if row["state"]=="committed" or row["receipt_round"]>config["receipt_round"]:
            continue
        request=dict(route="receipt",client=node,session=config["session"],round=row["receipt_round"],
                     id=row["contribution_id"],digest=row["digest"])
        reply=exchange(config["authority"],request)
        trigger(config,"C13",request["round"],node)
        if reply!=dict(state="committed",id=request["id"],digest=request["digest"]):
            raise ValueError("unconfirmed original contribution")
        store(path,dict(row,state="committed"))
        emit("RECEIPT_RECONCILED",request["round"],base=row["receipt_base"],**member(row))
        print("RECONCILED",node,request["round"],request["id"],os.getpid(),flush=True)
