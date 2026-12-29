"""Batch controls use isolated directories and never launch a native trial."""
import shutil
import uuid
from pathlib import Path

import pytest
import formal118b_plan as plan
import run_revision11_8b_batch as batch
from formal118b_stats import rows, interval, aggregate
from formal118b_verify import compare, sha


@pytest.fixture
def isolated():
    root=Path("work")/("batch-check-"+uuid.uuid4().hex)
    root.mkdir(parents=True)
    try:
        yield root
    finally:
        shutil.rmtree(root)


def test_matrix():
    assert len(plan.PLAN)==len({r["key"] for r in plan.PLAN})==25
    for seed in range(42,47):
        assert [(r["case"],r["mode"]) for r in plan.PLAN if r["seed"]==seed]==[
            ("smoke","N0"),("smoke","N2"),("C3","N2"),("C9","N2"),("C10","N2")]


def test_resume(isolated):
    assert len(batch.remaining(list(rows(isolated)),False,isolated))==25
    slot=plan.PLAN[0]
    directory=isolated/slot["key"]
    directory.mkdir()
    with pytest.raises(ValueError):
        batch.remaining(list(rows(isolated)),True,isolated)
    saved=directory/"verification.json"
    plan.save(saved,{"original":True})
    plan.save(directory/"result.json",dict(slot,state="verified",verification_sha256=sha(saved)))
    assert len(batch.remaining(list(rows(isolated)),True,isolated))==24
    with pytest.raises(FileExistsError):
        plan.save(saved,{})
    saved.write_text("{}")
    with pytest.raises(ValueError):
        batch.remaining(list(rows(isolated)),True,isolated)


@pytest.mark.parametrize("state",["safe_rejection","unexpected_failure","timeout",
                                  "failed_verification","missing_trigger","interrupted"])
def test_stops(state,isolated):
    with pytest.raises(ValueError):
        batch.remaining([dict(plan.PLAN[0],state=state)],True,isolated)


def test_drift(isolated,monkeypatch):
    monkeypatch.setattr(plan,"ROOT",isolated/"formal")
    monkeypatch.setattr(plan,"sources",lambda:{})
    plan.freeze()
    plan.frozen()
    monkeypatch.setattr(plan,"sources",lambda:{"changed":"sha"})
    with pytest.raises(ValueError,match="drift"):
        plan.frozen()


def test_divergence():
    ref=dict(seed=42,case="smoke",mode="N0",trajectory={"rounds":[{"aggregate":"a"}]})
    with pytest.raises(ValueError,match="divergence"):
        compare(dict(seed=42,trajectory={"rounds":[{"aggregate":"b"}]}),ref)
    with pytest.raises(ValueError,match="seed"):
        compare(dict(seed=43),ref)


def test_empty_summary(isolated):
    r=aggregate("C3","N2",list(rows(isolated)))
    assert r["planned"]==5 and r["attempted"]==0 and r["wilson95"] is None
    assert interval(5,5)[0]==pytest.approx(.56552,abs=.0001)
