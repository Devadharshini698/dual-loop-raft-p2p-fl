"""Create per-node pairwise key files in a NEW private deployment directory."""
import argparse
import base64
import itertools
import json
import secrets
from pathlib import Path
from .config import load_lab_config


def generate(config_path, output):
    config = load_lab_config(config_path)
    root = Path(output)
    root.mkdir(mode=0o700, parents=False, exist_ok=False)
    keys = {node.node_id: {} for node in config.nodes}
    for a, b in itertools.combinations(keys, 2):
        key = base64.b64encode(secrets.token_bytes(32)).decode('ascii')
        keys[a][b] = keys[b][a] = key
    for node, values in keys.items():
        with (root / f'{node}.json').open('x', encoding='utf-8') as handle:
            json.dump(values, handle)
    return root


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    print(generate(args.config, args.output))
    print('Restrict Windows ACLs to the service account; distribute only each node file.')


if __name__ == '__main__':
    main()
