"""Real UDP snapshot catch-up check on one host; preserves its evidence."""
import argparse
from experiment_artifacts import provenance, sidecar
import json
from pathlib import Path
from .load_trial import make_cluster, commit_one, on_clock
from .runtime import PhysicalNodeRuntime
from .demo import _wait_for_leader, _wait_until


def run(root):
    config, nodes = make_cluster(Path(root).resolve())
    active = list(nodes)
    try:
        leader = _wait_for_leader(active, 5)
        stopped = next(n for n in active if n is not leader)
        active.remove(stopped)
        stopped.close()
        for i in range(25):
            commit_one(active, dict(type='put', key='model', value=i))
        snapshot = on_clock(leader, lambda node: node.compact())
        restarted = PhysicalNodeRuntime(config, stopped.spec.node_id, config.cluster_id, 999)
        nodes.append(restarted)
        active.append(restarted)
        restarted.start()
        _wait_until(lambda: restarted.node.log.base == 24, 8)
        commit_one(active, dict(type='put', key='model', value=25))
        _wait_until(lambda: all(n.node.commit_index == 25 for n in active), 8)
        hashes = [on_clock(n, lambda node: node.log.prefix_checksum(25)) for n in active]
        assert snapshot['index'] == 24 and len(set(hashes)) == 1
        result = dict(mode='single_host_real_udp', snapshot_index=snapshot['index'],
                      committed_index=on_clock(restarted, lambda n: n.commit_index),
                      offline_follower_caught_up=on_clock(restarted, lambda n: n.log.base == snapshot['index']),
                      prefix_hashes_match=len(set(hashes)) == 1)
        path = Path(config.evidence_root) / config.cluster_id / 'snapshot-smoke.json'
        path.write_text(json.dumps(result, indent=2), encoding='utf-8')
        sidecar(path, provenance("snapshot_smoke", [100,101,102,999], {"writes":26},
                "Local UDP peers", "Read follower snapshot and commit indexes and compare prefix hashes"))
        return path, result
    finally:
        for node in nodes:
            node.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', default='results/snapshot-smoke')
    args = parser.parse_args()
    path, result = run(args.output)
    print(path)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
