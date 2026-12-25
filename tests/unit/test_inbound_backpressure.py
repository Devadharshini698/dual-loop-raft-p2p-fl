import threading
import pytest
from physical_testbed.clock import MonotonicClock


def test_inbound_overload_preserves_timers_and_recovers():
    entered, release, timer_done = threading.Event(), threading.Event(), threading.Event()
    clock = MonotonicClock(inbound_limit=1)
    def blocked():
        entered.set()
        release.wait(2)
    try:
        assert clock.submit_inbound(blocked)
        assert entered.wait(1)
        assert not clock.submit_inbound(lambda: None)
        assert clock.inbound_rejected == 1
        clock.call_later(0, timer_done.set)
        release.set()
        assert timer_done.wait(1)
        assert clock.inbound_pending == 0
        assert clock.submit_inbound(lambda: None)
    finally:
        release.set()
        clock.close()


def test_shutdown_cancels_queued_work_and_reports_running_callback():
    entered, release, unexpected = threading.Event(), threading.Event(), threading.Event()
    clock = MonotonicClock()
    def blocked():
        entered.set()
        release.wait(2)
    try:
        assert clock.submit_inbound(blocked)
        assert entered.wait(1)
        assert clock.submit_inbound(unexpected.set)
        clock.call_later(1000, unexpected.set)
        with pytest.raises(TimeoutError, match='still running'):
            clock.close(timeout=0.01)
        assert not clock.submit_inbound(unexpected.set)
        assert clock.inbound_pending == 1
        release.set()
        clock.close()
        assert clock.inbound_pending == 0
        assert not unexpected.is_set()
        assert not clock._queue
    finally:
        release.set()
        clock.close()


def test_shutdown_from_callback_is_rejected_without_deadlock():
    done, errors = threading.Event(), []
    clock = MonotonicClock()
    def callback():
        try:
            clock.close()
        except RuntimeError as error:
            errors.append(str(error))
        finally:
            done.set()
    try:
        clock.submit_inbound(callback)
        assert done.wait(1)
        assert errors
    finally:
        clock.close()
