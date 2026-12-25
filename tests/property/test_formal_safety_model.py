"""The bounded model mechanically checks ML remains advisory."""
from formal.check_raft_safety import State, check, elect

def test_bounded_raft_safety_model() -> None:
    report = check(depth=4)
    assert report["passed"]
    assert report["states_checked"] >= 10
    assert set(report["invariants"]) == {"election_safety", "term_monotonicity", "committed_log_prefix"}

def test_advisory_timeout_does_not_change_vote_result() -> None:
    initial = State()
    fast = elect(initial, candidate=0, term=1, timeout=75)
    slow = elect(initial, candidate=0, term=1, timeout=500)
    assert fast is not None and slow is not None
    assert (fast.terms, fast.votes, fast.leaders) == (slow.terms, slow.votes, slow.leaders)
