"""Opt-in validation fixture. Publish one fixed advisory encoder through native Raft."""
import base64
from src.ml.fast_loop import SplitFailureClassifier
from src.ml.compact_encoder import pack, pack_exact
from src.core.types import Role


def fixture(mode):
    weights = SplitFailureClassifier(seed=42).get_encoder_weights()
    data = (b''.join(a.astype('<f8').tobytes() for a in weights.values())
            if mode == 'original' else {'lossless': pack_exact, 'int16': pack}[mode](weights))
    return dict(type='validation_encoder', format=mode, data=base64.b64encode(data).decode())


def publish(runtime, mode):
    payload = fixture(mode)
    def submit():
        node = runtime.node
        if any(entry.value == payload for entry in node.log):
            return
        if node.role is Role.LEADER:
            node.propose(payload)
        else:
            runtime.clock.call_later(runtime.config.heartbeat_interval_ms, submit)
    runtime.clock.call_later(runtime.config.heartbeat_interval_ms, submit)
