"""Presentation snapshots only. No RPCs, votes or decisions are submitted to the research runtime."""

LINK_EVENTS = {
    4: ("Node 1 suspects Node 3", "Scripted gap. Node 1 asks Node 4 for its last observation."),
    6: ("Standard view · Node 3 campaigns", "Local timeout. Node 3 increments T7 to T8 and votes for itself."),
    8: ("Dual-loop view · Node 4 replies", "Scripted recent contact with Node 3, boot 3. Only Node 1 receives this report."),
    11: ("Standard view · Node 1 steps down", "The delayed T8 request arrives. The T7 leader becomes a T8 follower."),
    12: ("Standard view · Node 3 wins", "Self + Nodes 2 and 4 form a T8 majority in this example."),
    13: ("Standard view · Node 5 updates", "Node 5 follows Node 3 after receiving its T8 heartbeat."),
    14: ("Direct path restored", "The original link fault ends. Local terms never roll back."),
}
CRASH_EVENTS = {
    5: ("Missing heartbeats", "The remaining voters wait for a local timeout."),
    6: ("Node 2 starts an election", "Timeout expires. T7 becomes T8 locally. Node 2 votes for itself and sends RequestVote."),
    7: ("Node 2 wins term 8", "Grants from Nodes 3 and 4 plus Node 2's own vote reach 3 of 5. Node 1 restarts."),
    8: ("Successor heartbeats", "Node 5 observes T8. Only Node 2 leads. FL handover is separate from voting."),
}


def edge(source, target, kind):
    return dict(source=f"node-{source}", target=f"node-{target}", kind=kind)


def election(scenario, tick):
    """Only the illustrative election channel. Heartbeat routes stay independently inspectable."""
    if scenario == "leader":
        runner, grants, won = 2, (3, 4), 7
    elif scenario == "ambiguous":
        runner, grants, won = 3, (2, 4), 12
    else:
        return None
    if tick < 6:
        return None
    ballots = [runner] if tick < won else [runner, *grants]
    arrows = []
    if tick == 6:
        arrows = [edge(runner, i, "request") for i in range(1, 6)
                  if i != runner and not (scenario == "leader" and i == 1)]
    if scenario == "ambiguous" and tick == 11:
        arrows = [edge(3, 1, "request")]
    if tick == won:
        arrows = [edge(i, runner, "grant") for i in grants]
    return dict(candidate=runner, term=8, votes=ballots, required=3, voters=5,
                won=len(ballots) >= 3, arrows=arrows, both=scenario == "leader")


def local_terms(nodes, scenario, tick, standard):
    """Apply the illustrative message-arrival history to copies of the visible nodes."""
    if scenario == "leader" and tick >= 6:
        if tick == 6:
            nodes[1].update(role="candidate", status="candidate")
        for node, arrival in zip(nodes, (13, 6, 7, 7, 8), strict=True):
            node["term"] = 8 if tick >= arrival else 7
    if standard and scenario == "ambiguous" and tick >= 6:
        for node, arrival in zip(nodes, (11, 12, 6, 12, 13), strict=True):
            if tick >= arrival:
                node.update(term=8, role="follower", status="follower")
        role = "candidate" if tick < 12 else "leader"
        nodes[2].update(role=role, status=role)
    return nodes


def standard_routes(tick):
    if tick == 11:
        return []
    return [edge(3, i, "heartbeat") for i in (1, 2, 4, 5)]
