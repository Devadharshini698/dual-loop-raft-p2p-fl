from unittest.mock import Mock, patch
import os
import shutil
import socket
import pytest
from physical_testbed.supervise_flower import (check_worker_logs, prefer_flower_scripts,
                                               supervise, wait_for_listener)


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


def test_listener_readiness_uses_live_child_and_open_port():
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        listener.listen()
        process = Mock()
        process.poll.return_value = None
        wait_for_listener(process, '127.0.0.1', listener.getsockname()[1], 'test', timeout=1)


def test_listener_readiness_fails_on_child_exit_and_closed_port():
    process = Mock()
    process.poll.return_value = 17
    with pytest.raises(RuntimeError, match='exit code 17'):
        wait_for_listener(process, '127.0.0.1', 1, 'SuperNode', timeout=1)
    process.poll.return_value = None
    with pytest.raises(TimeoutError, match='did not listen'):
        wait_for_listener(process, '127.0.0.1', 1, 'SuperNode', timeout=0.01)


def test_worker_policy_denial_is_reported_without_launching_worker(tmp_path):
    (tmp_path / 'supernode0.log').write_text(
        'OSError: [WinError 4551] An Application Control policy has blocked this file')
    with pytest.raises(RuntimeError, match='Application Control'):
        check_worker_logs(tmp_path)


def test_flower_child_executable_prefers_active_environment(tmp_path):
    scripts = tmp_path / 'scripts'
    scripts.mkdir()
    for name in ('flower-superexec', 'flwr-clientapp', 'flwr-serverapp'):
        executable = scripts / (name + '.exe' if os.name == 'nt' else name)
        executable.touch()
        if os.name != 'nt':
            executable.chmod(0o755)
    configured = prefer_flower_scripts({'PATH': str(tmp_path / 'old')}, scripts)
    for name in ('flower-superexec', 'flwr-clientapp', 'flwr-serverapp'):
        expected = scripts / (name + '.exe' if os.name == 'nt' else name)
        assert os.path.normcase(shutil.which(name, path=configured['PATH'])) == os.path.normcase(str(expected))
