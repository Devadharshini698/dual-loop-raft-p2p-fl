"""Peer and Flower application seeds must remain independently controllable."""
import ast
from pathlib import Path
import subprocess
import sys

from flowerapp.dual_loop_flower.client_app import partitions


RUNNER = Path(__file__).parents[2] / "run_loopback_flower_resume.py"


def config_builder():
    tree = ast.parse(RUNNER.read_text(encoding="utf8"))
    node = next(item for item in tree.body if isinstance(item, ast.FunctionDef)
                and item.name == "flower_run_config")
    namespace = {}
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(RUNNER), "exec"), namespace)
    return namespace["flower_run_config"]


def test_application_seed_is_sent_to_flower_run_config():
    config = config_builder()(2, "healthy", "checkpoint.db", 73)
    assert "seed=73" in config and "num-rounds=2" in config
    assert "experiment-id='healthy'" in config
    assert "checkpoint-path='checkpoint.db'" in config


def test_application_seed_changes_client_data_independently():
    first = partitions(0, 5, 90, 6, 42)["train"][0]
    second = partitions(0, 5, 90, 6, 73)["train"][0]
    assert first.shape == second.shape
    assert (first != second).any()


def test_negative_application_seed_is_rejected_before_run(tmp_path):
    result = subprocess.run([sys.executable, str(RUNNER), "--application-seed", "-1"],
                            cwd=tmp_path, capture_output=True, text=True, check=False)
    assert result.returncode != 0
    assert "application seed must be nonnegative" in result.stderr
