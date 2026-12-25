from unittest.mock import Mock, patch
from physical_testbed.supervise_flower import supervise


def test_supervisor_stops_after_restart_budget():
    process = Mock(returncode=1)
    process.poll.return_value = 1
    stop = Mock()
    stop.is_set.return_value = False
    with patch('subprocess.Popen', return_value=process) as spawn:
        assert supervise(['flower-superlink'], 2, stop) == 1
        assert spawn.call_count == 3
        assert stop.wait.call_count == 2


def test_supervisor_does_not_restart_clean_shutdown():
    process = Mock(returncode=0)
    process.poll.return_value = 0
    with patch('subprocess.Popen', return_value=process) as spawn:
        assert supervise(['flower-superlink']) == 0
        assert spawn.call_count == 1
