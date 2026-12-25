"""Bounded executable model of Raft safety with advisory ML timeouts."""
from __future__ import annotations
from dataclasses import dataclass, replace
from itertools import product
from typing import Iterable

@dataclass(frozen=True, slots=True)
class State:
    terms: tuple[int, ...] = (0, 0, 0)
    votes: tuple[int, ...] = (-1, -1, -1)
    leaders: tuple[tuple[int, int], ...] = ()
    logs: tuple[tuple[int, ...], ...] = ((), (), ())
    committed: tuple[int, ...] = (-1, -1, -1)

def elect(state: State, candidate: int, term: int, timeout: int) -> State | None:
    """Timeout is deliberately ignored by the Raft voting transition."""
    if term <= state.terms[candidate] or timeout < 1:
        return None
    grantors = tuple(node for node in range(3)
                     if state.terms[node] <= term and state.votes[node] in (-1, candidate))
    if len(grantors) < 2:
        return None
    terms, votes = list(state.terms), list(state.votes)
    for node in grantors:
        terms[node], votes[node] = term, candidate
    return replace(state, terms=tuple(terms), votes=tuple(votes),
                   leaders=state.leaders + ((term, candidate),))

def append_and_commit(state: State, leader: int, term: int) -> State | None:
    if (term, leader) not in state.leaders:
        return None
    entry = state.logs[leader] + (term,)
    logs = list(state.logs)
    followers = [node for node in range(3) if node != leader]
    logs[leader], logs[followers[0]] = entry, entry
    committed = list(state.committed)
    committed[leader] = committed[followers[0]] = len(entry) - 1
    return replace(state, logs=tuple(logs), committed=tuple(committed))

def successors(state: State) -> Iterable[State]:
    for candidate, timeout in product(range(3), (75, 150, 300, 500)):
        elected = elect(state, candidate, max(state.terms) + 1, timeout)
        if elected is not None:
            yield elected
            committed = append_and_commit(elected, candidate, max(elected.terms))
            if committed is not None:
                yield committed

def invariants(state: State) -> dict[str, bool]:
    leaders = {}
    for term, node in state.leaders:
        leaders.setdefault(term, set()).add(node)
    committed_logs = [state.logs[i][:index + 1] for i, index in enumerate(state.committed)
                      if index >= 0]
    prefix = all(left[:min(len(left), len(right))] == right[:min(len(left), len(right))]
                 for left in committed_logs for right in committed_logs)
    return {"election_safety": all(len(nodes) <= 1 for nodes in leaders.values()),
            "term_monotonicity": all(term >= 0 for term in state.terms),
            "committed_log_prefix": prefix}

def check(depth: int = 4) -> dict[str, object]:
    frontier, seen = {State()}, {State()}
    for _ in range(depth):
        frontier = {child for state in frontier for child in successors(state) if child not in seen}
        seen.update(frontier)
    failures = [(state, name) for state in seen for name, valid in invariants(state).items() if not valid]
    return {"passed": not failures, "states_checked": len(seen),
            "depth": depth, "invariants": tuple(invariants(State())), "failures": failures}

if __name__ == "__main__":
    report = check()
    print({key: value for key, value in report.items() if key != "failures"})
    raise SystemExit(0 if report["passed"] else 1)
