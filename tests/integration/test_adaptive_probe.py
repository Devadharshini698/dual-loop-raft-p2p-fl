from src.partition_guard import AlternateProbe
from src.core.clock_network import VirtualClock
from run_adaptive_probe_study import trial


def test_short_restart_boot_confirmation():
    result = trial(72006, 'Short restart', True)
    assert result['confirmed'] == 1
    assert result['restart_reports'] == 1


def test_silent_backoff_and_reset():
    clock = VirtualClock()
    probe = AlternateProbe(clock, 9, loss=1)
    probe.adaptive = True
    for now in range(0, 6000, 100):
        clock.advance_to(now)
        probe.request(now)
    assert len(probe.net.records) == 36
    probe.reset_gap()
    clock.advance_to(6000)
    probe.request(6000)
    assert len(probe.net.records) == 37
