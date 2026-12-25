from types import SimpleNamespace
import pytest
pytest.importorskip('flwr')
from flowerapp.dual_loop_flower.server_app import distinct_voter_signature


def result(voter, term=2, leader='node1'):
    return None, SimpleNamespace(metrics=dict(raft_voter_id=voter, raft_term=term,
                                              raft_leader=leader))


def test_many_clients_cannot_multiply_one_raft_voters_weight():
    assert distinct_voter_signature([result('node1')] * 100, 2) is None


def test_client_count_can_exceed_voter_count():
    reports = [result(f'node{i}') for i in (1, 2, 3) for _ in range(10)]
    assert distinct_voter_signature(reports, 2) == (2, 'node1')


def test_conflicting_reports_from_one_voter_are_excluded():
    reports = [result('node1'), result('node1', leader='node2'), result('node2')]
    assert distinct_voter_signature(reports, 2) is None


def test_missing_voter_identity_cannot_count_as_agreement():
    assert distinct_voter_signature([result(''), result('node1')], 2) is None
