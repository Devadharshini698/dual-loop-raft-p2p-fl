"""Optional per-process observation only. No read or recovery API."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys
import threading
import time
import uuid

BOOT = uuid.uuid4().hex
LOCK = threading.Lock()
SEQ = 0
LOCAL = None
ROLE = "client"
EVENTS = """CONTRIBUTION_RECEIVED CONTRIBUTION_VALIDATED CONTRIBUTION_COLLECTED
MEMBERSHIP_SELECTED MANIFEST_STAGED AGGREGATE_COMPUTED RAFT_AUTHORIZATION_CONFIRMED
CRASH_INJECTION_ARMED CHECKPOINT_PERSISTED RECEIPT_RECONCILED RECOVERY_STARTED
RECOVERY_COMPLETED SERVER_STARTED MANIFEST_RESTORED CLIENT_SUBMITTED""".split()


def enabled():
    return bool(os.environ.get("EVIDENCE_V2_PATH"))


def emit(event, rid, **fields):
    global SEQ
    if not enabled():
        return
    with LOCK:
        SEQ += 1
        try:
            directory = Path(os.environ["EVIDENCE_V2_PATH"])
            row = dict(schema=2, experiment=os.environ["EVIDENCE_V2_KEY"],
                       attempt=os.environ["EVIDENCE_V2_ATTEMPT"], session="healthy",
                       event=event, logical=rid, local=LOCAL, role=ROLE, pid=os.getpid(),
                       boot=BOOT, seq=SEQ, ns=time.monotonic_ns(),
                       utc=datetime.now(timezone.utc).isoformat(), outcome="observed", **fields)
            data = json.dumps(row, sort_keys=True, allow_nan=False).encode()+b"\n"
            with (directory/(str(os.getpid())+"-"+BOOT+".jsonl")).open("xb" if SEQ==1 else "ab") as stream:
                if stream.write(data)!=len(data):
                    raise OSError("short write")
                stream.flush()
                os.fsync(stream.fileno())
        except Exception as error:
            try:
                (directory/(BOOT+".failed")).touch()
            except OSError:
                pass
            print("EVIDENCE_WRITE_FAILED", BOOT, SEQ, repr(error), file=sys.stderr, flush=True)


def member(record):
    return {k:record[k] for k in ("client","contribution_id","digest","samples")}


def transport(event, body, token, route, result=None):
    if not enabled():
        return
    metrics=body["metrics"]
    fields=dict(token=token, route=route, client=metrics["node_id"], base=metrics["receipt_base"])
    if result is not None:
        from .receipts import contribution_record
        context={k:metrics[k] for k in ("receipt_session","receipt_round","receipt_base")}
        fields.update(member(contribution_record(result,context)))
    emit(event,metrics["receipt_round"],**fields)


def manifest_event(event, manifest, **values):
    if enabled():
        encoded=json.dumps(manifest,sort_keys=True,separators=(",",":")).encode()
        emit(event,manifest["round"],base=manifest["base"],
             manifest=hashlib.sha256(encoded).hexdigest(),**values)


def persisted(checkpoint,manifest):
    if not enabled():
        return
    from contextlib import closing
    try:
        with closing(checkpoint._connect()) as db:
            digest=db.execute("SELECT digest FROM completed_round WHERE experiment=? AND round=?",
                              (manifest["session"],manifest["round"])).fetchone()[0]
        manifest_event("CHECKPOINT_PERSISTED",manifest,checkpoint=digest)
    except Exception as error:
        print("EVIDENCE_WRITE_FAILED",repr(error),file=sys.stderr,flush=True)

