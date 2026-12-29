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

BOOT = uuid.uuid4().hex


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


def _round_number(path):
    if not path.stem.isascii() or not path.stem.isdecimal() or path.stem.startswith("0"):
        raise ValueError(f"invalid journal filename: {path.name}")
    return int(path.stem)


def _pending_request(path, config, node):
    from .contribution_transport import unique_keys
    row = json.loads(path.read_bytes(), object_pairs_hook=unique_keys)
    if not isinstance(row, dict) or row.get("client") != node or row.get("receipt_session") != config["session"]:
        raise ValueError(f"wrong client journal: {path.name}")
    logical = row.get("receipt_round")
    if type(logical) is not int or logical != _round_number(path) or row.get("state") not in ("pending", "committed"):
        raise ValueError(f"invalid journal round or state: {path.name}")
    if row["state"] == "committed" or logical > config["receipt_round"]:
        return None

    # Never use a damaged local identity or payload to ask for confirmation.
    ctx = {k: row[k] for k in ("receipt_session", "receipt_round", "receipt_base")}
    tensors = [base64.b64decode(t, validate=True) for t in row["tensors"]]
    result = SimpleNamespace(metrics=dict(ctx, contributor_id=node), num_examples=row["samples"],
                             parameters=Parameters(tensors=tensors, tensor_type="numpy.ndarray"))
    original = contribution_record(result, ctx)
    if original is None or any(original[k] != row[k] for k in ("contribution_id", "digest")):
        raise ValueError(f"invalid retained contribution: {path.name}")
    request = dict(route="receipt", client=node, session=config["session"], round=logical,
                   id=row["contribution_id"], digest=row["digest"])
    return row, request


def _receipt_issue(reply, request):
    if reply == dict(state="committed", id=request["id"], digest=request["digest"]):
        return None
    if isinstance(reply, dict):
        for key in ("id", "digest"):
            if key in reply and reply[key] != request[key]:
                return f"integrity: mismatched {key}"
        if reply.get("state") in ("unknown", "rejected", "pending"):
            return f"unconfirmed: {reply['state']}"
    return "integrity: malformed receipt"


def reconcile(config, node):
    """Visit each eligible round once. Local corruption and storage failures are fatal."""
    from .contribution_transport import exchange
    directory = location(config, node, config["receipt_round"]).parent
    files = (p for p in directory.iterdir() if p.suffix == ".json")
    failures = []
    attempted = 0
    for path in sorted(files, key=_round_number):
        pending = _pending_request(path, config, node)
        if pending is None:
            continue
        row, request = pending
        attempted += 1
        try:
            reply = exchange(config["authority"], request)
        except (OSError, EOFError) as error:
            issue = f"transport: {type(error).__name__}"
        except ValueError as error:
            issue = f"integrity: invalid response frame ({error})"
        else:
            trigger(config, "C13", request["round"], node)
            issue = _receipt_issue(reply, request)
        if issue:
            failures.append(f"round {request['round']} ({issue})")
            print("RECEIPT_UNRESOLVED", node, request["round"], issue, flush=True)
            continue
        store(path, dict(row, state="committed"))
        print("RECONCILED", node, request["round"], request["id"], os.getpid(), flush=True)
    if failures:
        raise ValueError(f"unconfirmed original contribution for {node}, "
                         f"{len(failures)}/{attempted} unresolved: " + ", ".join(failures))
