import pytest
from physical_testbed.load_trial import run_trial, on_clock
from physical_testbed.clock import MonotonicClock
from types import SimpleNamespace


def test_load_trial_rejects_invalid_limits_before_starting_nodes():
    for duration, rate, payload in [(1, 10, 0), (2, 0, 0), (2, 101, 0), (2, 10, 20000)]:
        with pytest.raises(ValueError):
            run_trial('unused', duration, rate, payload)


def test_scheduler_submission_returns_value_and_propagates_error():
    clock = MonotonicClock()
    runtime = SimpleNamespace(clock=clock, node=SimpleNamespace(value=7))
    try:
        assert on_clock(runtime, lambda node: node.value) == 7
        with pytest.raises(ZeroDivisionError):
            on_clock(runtime, lambda node: 1 / 0)
    finally:
        clock.close()
