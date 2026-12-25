"""Election retry timing using membership and local term; voting is unchanged."""


def election_timeout(node):
    if node.timeout_planner:
        return node.timeout_planner.get_timeout_decision(node,node.leader_id)
    random_delay=float(node.rng.uniform(150.,300.))
    if node.stagger_retries and node.leader_id is None and node.voted_for is not None:
        members=sorted((*node.peers,node.node_id))
        # A two-position rotation visits every slot in odd-sized clusters.
        double = node.replication is not None and node.replication.double_retry_rotation
        stride = 2 if double and len(members)%2 else 1
        rank=(members.index(node.node_id)-stride*node.current_term)%len(members)
        if node.replication is not None and node.replication.stable_retry_order:
            rank=members.index(node.node_id)
        jitter = 5.0 if node.replication is None else node.replication.retry_jitter_ms
        return max(112.5,2.*node.heartbeat_interval_ms)+50.*rank+(random_delay%jitter)
    return random_delay


def heartbeat_allowed(node, epoch):
    from .types import Role
    return (epoch == node._heartbeat_epoch and node.role is Role.LEADER
            and not (node.stop_crashed_heartbeats and node.node_id in node.network.crashed))
