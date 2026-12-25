"""Fail-closed TLS launch commands for Flower 1.40 physical adapters."""
import argparse
import json
import ssl
import subprocess
import sys
from pathlib import Path
from .supervise_flower import supervise


def tls_flags(directory):
    root = Path(directory).resolve()
    ca, cert, key = (root / name for name in ('ca.pem', 'server.pem', 'server.key'))
    context = ssl.create_default_context(cafile=str(ca))
    context.load_cert_chain(str(cert), str(key))
    return ['--ssl-ca-certfile', str(ca), '--ssl-certfile', str(cert),
            '--ssl-keyfile', str(key)]


def executable(name):
    suffix = '.exe' if sys.platform == 'win32' else ''
    return str(Path(sys.executable).parent / (name + suffix))


def command(args):
    flags = tls_flags(args.certificates)
    if args.role == 'superlink':
        return [executable('flower-superlink'), *flags, '--host', args.host,
                '--port', str(args.port), '--database', str(Path(args.database).resolve()),
                '--disable-runtime-dependency-installation']
    if args.partition < 0:
        raise ValueError('partition must be non-negative')
    status = str(Path(args.status).resolve())
    if not Path(status).is_file():
        raise ValueError('start the Raft node first; status file is missing')
    config = (f'partition-id={args.partition} node-id={json.dumps(args.node_id)} '
              f'raft-status-path={json.dumps(status)}')
    return [executable('flower-supernode'), *flags, '--root-certificates', flags[1],
            '--superlink', args.superlink, '--host', '127.0.0.1', '--port', str(args.port),
            '--node-config', config, '--max-retries', '30', '--max-wait-time', '300']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='role', required=True)
    for role in ('superlink', 'supernode'):
        item = sub.add_parser(role)
        item.add_argument('--certificates', required=True)
        item.add_argument('--port', type=int, default=8000 if role == 'superlink' else 9094)
        if role == 'superlink':
            item.add_argument('--host', default='0.0.0.0')
            item.add_argument('--database', required=True)
        else:
            item.add_argument('--superlink', required=True)
            item.add_argument('--partition', type=int, required=True)
            item.add_argument('--node-id', required=True)
            item.add_argument('--status', required=True)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error('invalid port')
    invocation = command(args)
    if args.role == 'superlink':
        raise SystemExit(supervise(invocation))
    raise SystemExit(subprocess.call(invocation))


if __name__ == '__main__':
    main()
