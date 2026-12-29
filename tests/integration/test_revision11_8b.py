"""Exercise durable local identity independently of managed pytest temp fixtures."""
import shutil
import uuid
from pathlib import Path
import numpy as np
import pytest
from flwr.common import ndarrays_to_parameters

from flowerapp.dual_loop_flower import recovery_study as study
from flowerapp.dual_loop_flower.receipts import digest_arrays


@pytest.fixture
def pending():
    root=Path("work")/("journal-"+uuid.uuid4().hex)
    root.mkdir(parents=True)
    base=[np.zeros((6,3)),np.zeros(3)]
    ctx=dict(receipt_session="healthy",receipt_round=1,receipt_base=digest_arrays(base))
    config=dict(ctx,study_dir=str(root),session="healthy",authority=1)
    metrics=dict(ctx,contributor_id="node1")
    try:
        study.remember(config,metrics,ndarrays_to_parameters([a+1 for a in base]),90)
        yield config,metrics,base
    finally:
        shutil.rmtree(root)


@pytest.mark.parametrize("key",["receipt_session","receipt_base"])
def test_wrong_context(pending,key):
    cfg,_,base=pending
    with pytest.raises(ValueError):
        study.replay(dict(cfg,**{key:"other"}),"node1",base)


def test_replay(pending):
    cfg,metrics,base=pending
    arrays=study.replay(cfg,"node1",base)
    assert all(np.array_equal(a,b+1) for a,b in zip(arrays,base))
    with pytest.raises(ValueError):
        study.remember(cfg,metrics,ndarrays_to_parameters(base),90)
    assert study.replay(dict(cfg,receipt_round=2),"node1",base) is None


@pytest.mark.parametrize("state",["unknown","rejected","pending","committed"])
def test_receipt(pending,monkeypatch,state):
    cfg,_,_=pending
    from flowerapp.dual_loop_flower import contribution_transport
    def reply(port,request):
        return dict(state=state,id=request["id"],digest="incorrect")
    monkeypatch.setattr(contribution_transport,"exchange",reply)
    with pytest.raises(ValueError):
        study.reconcile(cfg,"node1")
    path=study.location(cfg,"node1",1)
    assert study.json.loads(path.read_text())["state"]=="pending"
