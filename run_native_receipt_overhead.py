"""Isolate SQLite checkpoint and receipt persistence cost without network noise."""
import base64
import hashlib
import json
from pathlib import Path
import struct
import tempfile
from time import perf_counter,process_time
import tracemalloc

import numpy as np
from flwr.common import FitIns, FitRes, Code, Status, ndarrays_to_parameters
from flwr.common.serde import fit_ins_to_proto, fit_res_to_proto
from flowerapp.dual_loop_flower.checkpoint import RoundCheckpoint
from flowerapp.dual_loop_flower.receipts import digest_arrays
from run_matched_study import save


def measure(path, arrays, durable):
    cp=RoundCheckpoint(path,'benchmark',6)
    p=ndarrays_to_parameters(arrays)
    base=digest_arrays(arrays)
    tensors=[base64.b64encode(x).decode() for x in p.tensors]
    digest=hashlib.sha256(struct.pack('<Q',90)+base.encode()).hexdigest()
    tracemalloc.start()
    cpu,wall=process_time(),perf_counter()
    for rid in range(1,61):
        if durable:
            receipts=[dict(client=f'node{i}',contribution_id=f'{rid}:{i}',samples=90,
                           digest=digest,tensors=tensors) for i in range(5)]
            cp.save(rid,1,'node1',arrays,base=base,receipts=receipts)
        else:
            cp.save(rid,1,'node1',arrays)
    elapsed=(perf_counter()-wall)*1000/60
    cpu_ms=(process_time()-cpu)*1000/60
    peak=tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return dict(wall_ms_per_round=elapsed,cpu_ms_per_round=cpu_ms,
                traced_peak_bytes=peak,db_bytes=path.stat().st_size)


def metadata_bytes(arrays):
    params=ndarrays_to_parameters(arrays)
    cfg=dict(receipt_session='benchmark',receipt_round=1,receipt_base=digest_arrays(arrays))
    before=fit_ins_to_proto(FitIns(params,{})).ByteSize()
    after=fit_ins_to_proto(FitIns(params,cfg)).ByteSize()
    status=Status(Code.OK,'')
    r0=fit_res_to_proto(FitRes(status,params,90,{})).ByteSize()
    r1=fit_res_to_proto(FitRes(status,params,90,dict(cfg,contributor_id='node1'))).ByteSize()
    return dict(fit_instruction_extra_bytes=after-before,fit_response_extra_bytes=r1-r0)


if __name__=='__main__':
    arrays=[np.ones((6,3)),np.ones(3)]
    Path('work').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir='work') as folder:
        root=Path(folder).resolve()
        rows={str(flag):[measure(root/f'{flag}-{i}.db',arrays,flag) for i in range(3)] for flag in (False,True)}
    rows['protobuf_metadata']=metadata_bytes(arrays)
    save('native_receipt_overhead.json',rows)
    print(json.dumps(rows))
