"""Bounded Raft and application safety model with a replayable message slot."""
from dataclasses import dataclass, replace
from itertools import combinations

PEERS = range(3)
MAX_TERM = 2
MAX_LOG = 2


@dataclass(frozen=True, slots=True)
class State:
    terms: tuple = (0, 0, 0)
    votes: tuple = (-1, -1, -1)
    leaders: tuple = ()
    active: tuple = (False, False, False)
    up: tuple = (True, True, True)
    logs: tuple = ((), (), ())
    committed: tuple = (0, 0, 0)
    certified: tuple = ()
    applied: tuple = (0, 0, 0)
    receipts: tuple = (0, 0, 0)
    versions: tuple = (0, 0, 0)
    pending: tuple = (False, False, False)
    message: tuple = ()
    advice: bool = False


def put(values, index, value):
    return values[:index] + (value,) + values[index + 1:]


def freshness(log):
    return (log[-1][0] if log else 0, len(log))


def elect(state, candidate, term, timeout, quorum=None):
    """Collapse exchange of granted votes into a single election event."""
    if not state.up[candidate] or not state.terms[candidate] < term <= MAX_TERM:
        return None
    eligible = tuple(i for i in PEERS if state.up[i] and state.terms[i] <= term
                     and (state.terms[i] < term or state.votes[i] in (-1, candidate))
                     and freshness(state.logs[candidate]) >= freshness(state.logs[i]))
    if quorum is None:
        quorum = eligible
    if (len(set(quorum)) < 2 or candidate not in quorum
            or not set(quorum) <= set(eligible)):
        return None
    terms = tuple(term if i in quorum else state.terms[i] for i in PEERS)
    votes = tuple(candidate if i in quorum else state.votes[i] for i in PEERS)
    active = tuple(i == candidate if i in quorum else state.active[i] for i in PEERS)
    return replace(state, terms=terms, votes=votes, active=active,
                   leaders=state.leaders + ((term, candidate),))


def deliver(state):
    if not state.message:
        return None
    leader, peer, term, log, commit = state.message
    if not state.up[peer] or term < state.terms[peer]:
        return None
    # The message models catch-up from a matching empty anchor. Retain a
    # compatible suffix, as an older duplicate must not truncate it.
    updated = log if state.logs[peer][:len(log)] != log else state.logs[peer]
    return replace(state, logs=put(state.logs, peer, updated),
                   terms=put(state.terms, peer, term),
                   votes=put(state.votes, peer, -1 if term > state.terms[peer]
                             else state.votes[peer]),
                   active=put(state.active, peer, False),
                   committed=put(state.committed, peer, max(commit, state.committed[peer])))


def commit(state, leader):
    log = state.logs[leader]
    for index in range(len(log), state.committed[leader], -1):
        prefix = log[:index]
        if prefix[-1][0] != state.terms[leader]:
            continue
        if sum(candidate[:index] == prefix for candidate in state.logs) >= 2:
            return replace(state, committed=put(state.committed, leader, index),
                           certified=tuple(sorted(set(state.certified)
                                                  | {(state.terms[leader], prefix)})))
    return None


def finish(state, peer):
    index = state.applied[peer]
    term, kind = state.logs[peer][index]
    return replace(state, pending=put(state.pending, peer, False),
                   applied=put(state.applied, peer, index + 1),
                   receipts=put(state.receipts, peer, int(bool(state.receipts[peer]) or kind == 0)),
                   versions=put(state.versions, peer, max(state.versions[peer], term)
                                if kind == 1 else state.versions[peer]))


def actions(state):
    for i in PEERS:
        if not state.up[i]:
            yield "restart", replace(state, up=put(state.up, i, True))
            continue
        yield "crash", replace(state, up=put(state.up, i, False),
                               active=put(state.active, i, False),
                               pending=put(state.pending, i, False))
        for term in range(state.terms[i] + 1, MAX_TERM + 1):
            for quorum in combinations(PEERS, 2):
                if elected := elect(state, i, term, 150, quorum):
                    yield f"elect:{term}:{i}", elected
        if state.active[i]:
            yield from leader_actions(state, i)
        if state.pending[i]:
            yield "finish_apply", finish(state, i)
        elif state.applied[i] < state.committed[i]:
            yield "begin_apply", replace(state, pending=put(state.pending, i, True))
    if delivered := deliver(state):
        yield "deliver", delivered
    yield "advice", replace(state, advice=not state.advice)


def leader_actions(state, leader):
    log, term = state.logs[leader], state.terms[leader]
    if len(log) < MAX_LOG:
        for kind in (0, 1):
            yield "append", replace(state, logs=put(state.logs, leader, log + ((term, kind),)))
    for peer in PEERS:
        if peer != leader:
            yield "send", replace(state, message=(leader, peer, term, log, state.committed[leader]))
    if committed := commit(state, leader):
        yield "commit", committed


def invariants(state):
    prefixes = [log[:index] for log, index in zip(state.logs, state.committed)]
    matching = all(left[:i + 1] == right[:i + 1]
                   for left, right in combinations(state.logs, 2)
                   for i, (a, b) in enumerate(zip(left, right)) if a[0] == b[0])
    applied = [log[:index] for log, index in zip(state.logs, state.applied)]
    return {
        "election_safety": len({term for term, _ in state.leaders}) == len(state.leaders),
        "log_matching": matching,
        "committed_log_prefix": all(a[:min(len(a), len(b))] == b[:min(len(a), len(b))]
                                    for a, b in combinations(prefixes, 2)),
        "commit_bounds": all(0 <= applied <= committed <= len(log)
                             for applied, committed, log in
                             zip(state.applied, state.committed, state.logs)),
        "at_most_once_fl": state.receipts == tuple(int(any(kind == 0 for _, kind in log))
                                                  for log in applied),
        "encoder_version": state.versions == tuple(max((t for t, kind in log if kind == 1), default=0)
                                                   for log in applied),
    }


def transition_checks(before, after, action):
    old_prefixes = [log[:index] for log, index in zip(before.logs, before.committed)]
    durable = ("terms", "votes", "logs", "committed", "applied", "receipts", "versions")
    elections = after.leaders[len(before.leaders):]
    return {
        "term_monotonicity": all(a <= b for a, b in zip(before.terms, after.terms)),
        "vote_once_per_term": all(t != u or a == -1 or a == b for t, u, a, b in
                                  zip(before.terms, after.terms, before.votes, after.votes)),
        "leader_completeness": all(after.logs[peer][:len(prefix)] == prefix
                                   for term, peer in elections
                                   for committed_term, prefix in before.certified
                                   if committed_term < term),
        "committed_prefix_persists": all(log[:len(prefix)] == prefix for prefix, log
                                         in zip(old_prefixes, after.logs)),
        "leader_append_only": all(not active or not after.active[i]
                                  or before.terms[i] != after.terms[i]
                                  or after.logs[i][:len(log)] == log
                                  for i, (active, log) in enumerate(zip(before.active, before.logs))),
        "durable_restart": action not in ("crash", "restart") or all(
            getattr(before, key) == getattr(after, key) for key in durable),
        "advisory_only": action != "advice" or replace(after, advice=before.advice) == before,
    }


def check(depth=7):
    initial = State()
    frontier, seen = {initial}, {initial}
    failures, counts, layers = [], {}, [1]
    for _ in range(depth):
        next_layer = set()
        for state in frontier:
            for action, target in actions(state):
                name = action.split(":")[0]
                counts[name] = counts.get(name, 0) + 1
                checks = invariants(target) | transition_checks(state, target, action)
                failures.extend((action, name, state, target) for name, valid in checks.items()
                                if not valid)
                if target not in seen:
                    next_layer.add(target)
        seen.update(next_layer)
        frontier = next_layer
        layers.append(len(frontier))
    return {"passed": not failures, "states_checked": len(seen), "layers": layers,
            "depth": depth, "actions": counts, "failures": failures[:5],
            "invariants": tuple(invariants(initial) | transition_checks(initial, initial, ""))}


if __name__ == "__main__":
    report = check()
    print(report)
    raise SystemExit(0 if report["passed"] else 1)
