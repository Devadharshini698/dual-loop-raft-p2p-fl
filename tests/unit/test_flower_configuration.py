"""Check settings only. Do not launch any Flower workers or training."""
from pathlib import Path
import tomllib
from types import SimpleNamespace

import pytest

pytest.importorskip("flwr")
from flowerapp.dual_loop_flower.server_app import server_fn, training_requirements


def generic():
    project = Path(__file__).resolve().parents[2] / "flowerapp/pyproject.toml"
    return tomllib.loads(project.read_text("utf8"))["tool"]["flwr"]["app"]["config"]


@pytest.fixture
def study(tmp_path):
    states = tmp_path / "state"
    states.mkdir()
    return generic() | {"five-client-study": True, "min-training-clients": 5,
                        "experiment-id": "validation", "checkpoint-path": str(tmp_path / "checkpoint.db"),
                        "manifest-inbox": str(tmp_path / "inbox"), "raft-state-directory": str(states)}


def test_generic_minimum_retained():
    cfg = generic()
    assert cfg["five-client-study"] is False
    assert training_requirements(cfg) == (3, 3)
    assert training_requirements({"min-agreeing-peers": 2}) == (2, 2)
    assert training_requirements(cfg | {"min-training-clients": 7}) == (3, 7)
    strategy = server_fn(SimpleNamespace(run_config=cfg)).strategy
    assert strategy.min_fit_clients == 3 and strategy.checkpoint is None


def test_explicit_configuration_only(study):
    assert training_requirements(study) == (3, 5)
    assert not Path(study["checkpoint-path"]).exists()
    assert not Path(study["manifest-inbox"]).exists()
    strategy = server_fn(SimpleNamespace(run_config=study)).strategy
    assert strategy.min_fit_clients == strategy.min_available_clients == 5
    assert strategy.min_agreeing_peers == 3 and strategy.manifest_commit is not None


@pytest.mark.parametrize("key,bad", [
    ("min-training-clients", 0), ("min-training-clients", 4), ("min-training-clients", 6),
    ("min-agreeing-peers", 2), ("num-partitions", 4), ("num-partitions", 5.0),
    ("samples-per-peer", 10), ("feature-count", 3), ("experiment-id", " "),
    ("manifest-inbox", ""), ("checkpoint-path", ""), ("raft-state-directory", "relative"),
    ("five-client-study", "false"),
])
def test_incomplete_study_rejected_before_checkpoint(study, key, bad):
    with pytest.raises(ValueError, match=key):
        server_fn(SimpleNamespace(run_config=study | {key: bad}))
    assert not Path(study["checkpoint-path"]).exists()


@pytest.mark.parametrize("key", ["min-training-clients", "manifest-inbox", "checkpoint-path",
                                 "raft-state-directory", "min-agreeing-peers"])
def test_missing_study_setting(study, key):
    del study[key]
    with pytest.raises(ValueError, match=key):
        training_requirements(study)


def test_path_conflicts_and_wrong_types(study, tmp_path):
    file = tmp_path / "ordinary-file"
    file.write_bytes(b"existing")
    for changes in ({"manifest-inbox": str(file)}, {"raft-state-directory": str(tmp_path / "missing")},
                    {"manifest-inbox": study["raft-state-directory"]}, {"checkpoint-path": str(tmp_path)},
                    {"checkpoint-path": str(file / "child")}, {"manifest-inbox": str(file / "sub")}):
        with pytest.raises(ValueError):
            training_requirements(study | changes)
    assert file.read_bytes() == b"existing"
