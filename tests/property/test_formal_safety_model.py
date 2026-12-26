"""The bounded model mechanically checks ML remains advisory."""
from formal.check_raft_safety import State, actions, check, elect, transition_checks

def test_bounded_raft_safety_model() -> None:
    report = check(depth=4)
    assert report["passed"]
    assert report["states_checked"] >= 10
    assert {"election_safety", "term_monotonicity", "committed_log_prefix",
            "leader_completeness", "at_most_once_fl", "encoder_version"} <= set(report["invariants"])

def test_advisory_timeout_does_not_change_vote_result() -> None:
    initial = State()
    fast = elect(initial, candidate=0, term=1, timeout=75)
    slow = elect(initial, candidate=0, term=1, timeout=500)
    assert fast is not None and slow is not None
    assert (fast.terms, fast.votes, fast.leaders) == (slow.terms, slow.votes, slow.leaders)


def step(state, name, accept=lambda _: True):
    target = next(target for action, target in actions(state) if action == name and accept(target))
    assert all(transition_checks(state, target, name).values())
    return target


def test_delayed_duplicate_and_interrupted_application_across_terms():
    state = step(State(), "elect:1:0")
    state = step(state, "append", lambda s: s.logs[0][-1][1] == 0)
    state = step(state, "send", lambda s: s.message[1] == 1)
    state = step(state, "deliver")
    assert step(state, "deliver") == state
    assert elect(state, 2, 2, 150, (1, 2)) is None
    state = step(state, "commit")
    state = step(state, "send", lambda s: s.message[1] == 1 and s.message[-1] == 1)
    state = step(state, "deliver")
    state = step(state, "begin_apply", lambda s: s.pending[1])
    state = step(state, "crash", lambda s: not s.up[1])
    state = step(state, "restart")
    assert state.receipts[1] == 0 and not state.pending[1]
    state = step(state, "elect:2:1", lambda s: s.terms[2] == 2)
    assert not any(action == "deliver" for action, _ in actions(state))
    state = step(state, "begin_apply", lambda s: s.pending[1])
    state = step(state, "finish_apply")
    assert state.receipts[1] == 1
    for kind in (0, 1):
        version = step(state, "append", lambda s: len(s.logs[1]) == 2 and s.logs[1][-1][1] == kind)
        version = step(version, "send", lambda s: s.message[0:2] == (1, 2))
        version = step(version, "deliver")
        version = step(version, "commit")
        version = step(version, "begin_apply", lambda s: s.pending[1])
        version = step(version, "finish_apply")
        assert version.receipts[1] == 1
        assert version.versions[1] == (2 if kind == 1 else 0)
