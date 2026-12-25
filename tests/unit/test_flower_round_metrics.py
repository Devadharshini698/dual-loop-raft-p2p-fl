"""Networked Flower reports sample-weighted evaluation accuracy."""
import pytest

pytest.importorskip("flwr")
from flowerapp.dual_loop_flower.server_app import aggregate_accuracy


def test_round_accuracy_weights_clients_by_sample_count():
    result = aggregate_accuracy([(10, {"accuracy": 1.0}), (30, {"accuracy": 0.5})])
    assert result == {"accuracy": 0.625}


def test_round_accuracy_excludes_invalid_or_missing_measurements():
    invalid = [(0, {"accuracy": 1}), (2, {}), (3, {"accuracy": float("nan")}),
               (4, {"accuracy": 1.5}), (-1, {"accuracy": 0.5})]
    assert aggregate_accuracy(invalid) == {}
    assert aggregate_accuracy(invalid + [(2, {"accuracy": 0.75})]) == {"accuracy": 0.75}
