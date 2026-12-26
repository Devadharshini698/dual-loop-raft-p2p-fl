"""Replay observable evidence on disjoint training traces."""
from .ml.fast_loop import SplitFailureClassifier
from .ml.self_labeler import ProtocolSelfLabeler
from .recovery_trace import Trace


def observed_examples(trial):
    """Training replay. Only direct evidence and completed witness rounds resolve a gap."""
    trial.interrupt()
    labeler = trial.labeler = ProtocolSelfLabeler(require_confirmation=True)
    start = trial.clock.now_ms
    features = trial.training_vectors()
    for vector in features:
        trial.model.predict_proba(vector)
    labeler.suspect(start, trial.original.node_id, features[0], trial.last_boot,
                    heartbeat_interval_ms=40)
    for tick in range(1, 21):
        trial.probe()
        trial.clock.advance_to(start + tick*100)
        if labeler.resolved:
            break
        labeler.pending_suspicions[trial.original.node_id].witnesses.clear()
        for peer, heard in trial.replies.items():
            now = trial.clock.now_ms
            fresh = peer in trial.fresh_witnesses()
            labeler.observe_witness(now, trial.original.node_id, peer, True, fresh,
                                    trial.last_boot if fresh else None, age_ms=now-heard if fresh else 0.,
                                    defer=True)
        labeler.resolve_witnesses(trial.clock.now_ms, trial.original.node_id)
        labeler.expire(trial.clock.now_ms)
    if labeler.training_labels:
        resolved = labeler.training_labels[0]
        for vector in features:
            yield vector, int(resolved.label), resolved.confidence_weight


def fit_recovery_classifier(trial_type=None):
    """Offline fit on resolved training evidence, never the injected cause."""
    if trial_type is None:
        from .recovery_replay import RecoveryTrial
        trial_type = RecoveryTrial
    model = SplitFailureClassifier(seed=17, default_lr=.1)
    examples = []
    for seed in range(24):
        for fault in ("link", "crash"):
            trial = trial_type(Trace.generate(seed, fault, False), "current_gate", model)
            examples.extend(observed_examples(trial))
    for _ in range(30):
        for features, label, weight in examples:
            model.partial_fit(features, label, weight)
    model.training_seeds = frozenset(range(24))
    model.training_examples = len(examples)
    model.training_counts = [sum(int(y == i) for _, y, _ in examples) for i in range(3)]
    model.is_ready = (len(examples) >= 15 and min(model.training_counts[:2]) >= 2)
    return model
