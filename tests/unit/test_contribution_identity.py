"""Post-study identity compatibility, without dispatching jobs."""
from hashlib import sha256
from itertools import permutations
from types import SimpleNamespace

import numpy as np
import pytest

pytest.importorskip("flwr")
from flwr.common import ndarrays_to_parameters
from flowerapp.dual_loop_flower.receipts import contribution_record
from tools.verify_contribution_ids import verify

CTX = dict(receipt_session="healthy", receipt_round=1,
           receipt_base="e680666cbd349a3a96aab426874adaa945dbe031a8ff799696d689193e827be4")


def record(ctx, client="node1", count=90, value=1.0):
    params = ndarrays_to_parameters([np.full((6, 3), value), np.zeros(3)])
    result = SimpleNamespace(metrics=dict(ctx, contributor_id=client, raft_term=3),
                             num_examples=count, parameters=params)
    return contribution_record(result, ctx)


def test_all_context_permutations_match_original_round_one_record():
    expected = "fc0778e681f1272eb81d25e6ac79eebc2ca7a4a1ec370bde6735ba7ed63adcde"
    assert sha256(repr((*CTX.values(), "node1")).encode()).hexdigest() == expected
    assert {record(dict(p))["contribution_id"] for p in permutations(CTX.items())} == {expected}


@pytest.mark.parametrize("change", [
    {"receipt_session": "other"}, {"receipt_round": 2}, {"receipt_base": "1" * 64},
])
def test_context_and_contributor_identify_operation(change):
    original = record(CTX)
    for different in (record(CTX | change), record(CTX, client="node2")):
        assert different["contribution_id"] != original["contribution_id"]
        assert different["digest"] == original["digest"]


def test_payload_and_count_affect_digest_only():
    original = record(CTX)
    for altered in (record(CTX, value=2.0), record(CTX, count=91)):
        assert altered["contribution_id"] == original["contribution_id"]
        assert altered["digest"] != original["digest"]


@pytest.mark.parametrize("field", list(CTX))
def test_missing_context(field):
    assert record({k: v for k, v in CTX.items() if k != field}) is None


@pytest.mark.parametrize("bad", [
    {"extra": 3}, {"receipt_session": ""}, {"receipt_round": True}, {"receipt_round": 0},
    {"receipt_round": 1.0}, {"receipt_base": "Z" * 64}, {"receipt_base": None},
])
def test_identity_context_is_closed(bad):
    assert record(CTX | bad) is None


def test_frozen_manifest_and_journal_compatibility():
    members, states = verify()
    assert members == 1835
    assert dict(states) == {"committed": 1660, "pending": 49}
