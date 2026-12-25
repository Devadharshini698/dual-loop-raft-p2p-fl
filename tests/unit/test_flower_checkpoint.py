from unittest.mock import Mock, patch
from types import SimpleNamespace
import numpy as np
import pytest
pytest.importorskip('flwr')
from flowerapp.dual_loop_flower.checkpoint import RoundCheckpoint
from flowerapp.dual_loop_flower.server_app import RaftGatedFedAvg
from flwr.common import parameters_to_ndarrays
from flwr.common import ndarrays_to_parameters


def test_checkpoint_survives_reopen_and_rejects_regression(tmp_path):
    path = tmp_path / 'round.db'
    arrays = [np.ones((6, 3)), np.arange(3.)]
    checkpoint = RoundCheckpoint(path, 'trial', 6)
    checkpoint.save(4, 2, 'node1', arrays)
    restored = RoundCheckpoint(path, 'trial', 6)
    saved = restored.load()
    assert saved[:3] == (4, 2, 'node1')
    assert all(np.array_equal(a, b) for a, b in zip(arrays, saved[3]))
    with pytest.raises(ValueError):
        restored.save(3, 2, 'node1', arrays)
    with pytest.raises(ValueError):
        RoundCheckpoint(path, 'other-trial', 6).load()


def test_strategy_restores_parameters_and_gate_metadata():
    arrays = [np.ones((6, 3)), np.zeros(3)]
    checkpoint = Mock()
    checkpoint.load.return_value = (7, 3, 'node2', arrays)
    strategy = RaftGatedFedAvg(checkpoint=checkpoint)
    assert (strategy.round_offset, strategy.accepted_term, strategy.accepted_leader) == (7, 3, 'node2')
    restored = parameters_to_ndarrays(strategy.initialize_parameters(Mock()))
    assert all(np.array_equal(a, b) for a, b in zip(arrays, restored))


def test_checkpoint_requires_absolute_persistent_path():
    with pytest.raises(ValueError):
        RoundCheckpoint('relative.db', 'trial', 6)


def test_checkpoint_failure_does_not_advance_accepted_state():
    checkpoint = Mock()
    checkpoint.load.return_value = None
    checkpoint.save.side_effect = OSError('disk full')
    strategy = RaftGatedFedAvg(checkpoint=checkpoint, min_agreeing_peers=2)
    results = [(None, SimpleNamespace(metrics=dict(raft_voter_id=f'node{i}',
                 raft_term=1, raft_leader='node1'))) for i in (1, 2)]
    parameters = ndarrays_to_parameters([np.ones((6, 3)), np.zeros(3)])
    with patch('flwr.server.strategy.FedAvg.aggregate_fit', return_value=(parameters, {})):
        with pytest.raises(OSError):
            strategy.aggregate_fit(1, results, [])
    assert strategy.accepted_term == -1
