"""Post-run accounting; none of these values enter protocol decisions."""
from .benchmark_config import HORIZON, START
from ..core.types import FaultType


def training_accounting(trial):
    learners = [m.learner for m in trial.monitors.values() if m.learner is not None]
    labels = [l.engine.trained_labels - old for l, old in zip(learners, trial.inherited)]
    replay = [l.replays - old for l, old in zip(learners, trial.inherited_replay)]
    return dict(inherited_pretrained_samples=trial.inherited,
                new_online_labels=labels, online_gradient_updates=labels,
                replay_gradient_updates=replay,
                encoder_aggregation_attempts=max((getattr(l, "aggregation_attempts", 0)
                                                  for l in learners), default=0),
                committed_encoder_versions=max((getattr(l, "encoder_commits", 0)
                                                for l in learners), default=0),
                installed_encoder_versions=sum(getattr(l, "encoder_installs", 0)
                                               for l in learners),
                final_cumulative_samples=[l.engine.trained_labels for l in learners])


def timeline(trial, funnel, votes):
    completed = trial.work.completion
    eligible = [e["decision_at"] for e in funnel if e.get("eligible")]
    installed = [e["intervention_at"] for e in funnel if e.get("installed")]
    approved = [e["decision_at"] for e in funnel if e.get("planner_approved")]
    before = sum(completed is None or e["at"] <= completed for e in votes)
    return dict(fault_onset_ms=START if trial.events else None, initial_leader=trial.leader,
                first_suspicion_ms=min((e["suspicion_at"] for e in funnel), default=None),
                first_eligible_ms=min(eligible, default=None),
                first_planner_approved_ms=min(approved, default=None),
                first_intervention_ms=min(installed, default=None),
                elections_before_completion=before,
                elections_after_completion=len(votes)-before,
                fault_to_checkpoint_ms=completed-START if trial.events and completed else None,
                eligible_to_checkpoint_ms=completed-min(eligible)
                if eligible and completed is not None and min(eligible) <= completed else None,
                work_completed_before_eligibility=completed is not None and bool(eligible)
                and completed < min(eligible),
                work_completed_before_intervention=completed is not None and bool(installed)
                and completed < min(installed),
                simulation_horizon_ms=START+HORIZON)


def leader_quorum_available(trial, at):
    active = [fault for fault in trial.events if fault.start_time <= at < fault.end_time]
    if any(fault.fault_type is FaultType.NODE_CRASH and trial.leader in fault.target_nodes
           for fault in active):
        return False
    reachable = 1
    for peer in trial.nodes:
        if peer == trial.leader:
            continue
        crashed = any(f.fault_type is FaultType.NODE_CRASH and peer in f.target_nodes for f in active)
        dropped = any(f.fault_type is FaultType.LINK_DROP
                      and {trial.leader, peer} <= set(f.target_nodes) for f in active)
        reachable += not (crashed or dropped)
    return reachable >= len(trial.nodes) // 2 + 1
