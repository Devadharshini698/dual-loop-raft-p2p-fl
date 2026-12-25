"""Bounded SuperLink process restarts; NOT host failover or round recovery."""
import argparse
import subprocess
import sys
import threading
from pathlib import Path


def supervise(command, max_restarts=5, stop=None):
    stop = stop or threading.Event()
    failures = 0
    while not stop.is_set():
        process = subprocess.Popen(command)
        try:
            while process.poll() is None and not stop.wait(0.2):
                pass
        except KeyboardInterrupt:
            stop.set()
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
        if stop.is_set() or process.returncode == 0:
            return process.returncode
        failures += 1
        if failures > max_restarts:
            return process.returncode
        print(f"SuperLink exited {process.returncode}; restart {failures}", flush=True)
        stop.wait(min(30, 2 ** failures))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', required=True)
    parser.add_argument('--max-restarts', type=int, default=5)
    parser.add_argument('args', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.max_restarts < 0:
        parser.error('max-restarts must be non-negative')
    executable = Path(sys.executable).parent / ('flower-superlink.exe' if sys.platform == 'win32' else 'flower-superlink')
    extras = args.args[1:] if args.args[:1] == ['--'] else args.args
    command = [str(executable), '--database', str(Path(args.database).resolve()), *extras]
    raise SystemExit(supervise(command, args.max_restarts))


if __name__ == '__main__':
    main()
