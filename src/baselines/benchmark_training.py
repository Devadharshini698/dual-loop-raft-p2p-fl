"""Train on paired histories and exercise encoder transport over incremental Raft."""
import base64
from copy import deepcopy
from dataclasses import replace
import numpy as np

from ..calibration_training import ARMS, TRAIN_CASES, collect, head_hash, online, predict
from ..core.types import Role, MessageType
from ..ml.compact_encoder import pack, pack_exact, unpack, unpack_exact
from ..ml.fast_loop import FastLoopNodeEngine
from ..ml.online import OnlineLearner
from ..ml.slow_loop import EncoderReport, SlowFederatedAggregator
from .benchmark_config import TRAIN_SEEDS
from .benchmark_wire import cluster


def payload(weights, mode):
    if mode == "original":
        data = b"".join(w.astype("<f8").tobytes() for w in weights.values())
    else:
        data = {"lossless": pack_exact, "int16": pack}[mode](weights)
    return dict(format=mode, data=base64.b64encode(data).decode("ascii"))


def decode(value, template):
    data = base64.b64decode(value["data"], validate=True)
    if value["format"] == "original":
        raw = np.frombuffer(data, dtype="<f8")
        weights, offset = {}, 0
        for name, array in template.items():
            weights[name] = raw[offset:offset+array.size].reshape(array.shape)
            offset += array.size
        if offset != len(raw):
            raise ValueError("unexpected raw encoder size")
        return weights
    return {"lossless": unpack_exact, "int16": unpack}[value["format"]](data)


class Exchange:
    def __init__(self, method, learners):
        self.method, self.codec = method, method.codec
        self.learners = learners
        peers = tuple(map(str, range(len(learners))))
        self.network, self.nodes = cluster(TRAIN_SEEDS[0], training=True, peers=peers)
        self.network.clock.advance_to(650)
        self.leader = next(node for node in self.nodes.values() if node.role == Role.LEADER)
        self.reports = {}
        self.heads = {}
        self.aggregator = SlowFederatedAggregator()
        self.template = learners[0].engine.classifier.get_encoder_weights()
        self.network.receivers[self.leader.node_id] = self.receive

    def receive(self, msg):
        if msg.msg_type != MessageType.ENCODER_REPORT:
            self.leader.receive(msg)
            return
        body = msg.payload
        if (msg.term != self.leader.current_term or body["version"] != self.version
                or msg.sender_id not in self.nodes or body["format"] != self.codec):
            raise ValueError("invalid encoder report")
        weights = decode(body, self.template)
        if not self.method.personalize:
            self.heads[msg.sender_id] = body["head"]
        self.reports[msg.sender_id] = EncoderReport(msg.sender_id, weights, body["confidence"],
                                                    body["drift"], body["samples"], np.asarray(body["counts"]))

    def send_reports(self, blocks, version):
        self.version = version
        self.reports.clear()
        self.heads.clear()
        for peer, learner, rows in zip(self.nodes, self.learners, blocks, strict=True):
            engine = learner.engine
            confidence = [r["weight"] for r in rows if r["label"] >= 0]
            if not confidence:
                continue
            weights = engine.classifier.get_encoder_weights()
            data = dict(version=version, confidence=float(np.mean(confidence)), drift=engine.drift_score,
                        samples=len(confidence), counts=engine.class_counts.tolist(), **payload(weights, self.codec))
            if not self.method.personalize:
                data["head"] = [engine.classifier.Wh.tolist(), engine.classifier.bh.tolist()]
            msg = self.nodes[peer]._message(self.leader.node_id, MessageType.ENCODER_REPORT, data)
            if peer == self.leader.node_id:
                self.receive(msg)
            else:
                self.network.send(msg)
        self.network.clock.advance_to(self.network.clock.now_ms + 40)

    def commit(self):
        if len(self.reports) < self.leader.majority:
            raise RuntimeError("missing encoder quorum")
        reports = [self.reports[k] for k in sorted(self.reports)]
        weights = (self.aggregator.aggregate(reports) if self.method.robust else
                   {k: np.mean([r.encoder_weights[k] for r in reports], axis=0)
                    for k in self.template})
        entry = dict(type="encoder_version", version=self.version, **payload(weights, self.codec))
        decoded = decode(entry, self.template)
        entry["checksum"] = self.aggregator.checksum(decoded)
        if self.heads:
            entry["head"] = [np.mean([self.heads[p][i] for p in sorted(self.heads)], axis=0).tolist()
                             for i in range(2)]
        index = self.leader.propose(entry)
        self.network.clock.advance_to(self.network.clock.now_ms + 150)
        for node, learner in zip(self.nodes.values(), self.learners, strict=True):
            if node.commit_index < index or node.log[index].value != entry:
                raise RuntimeError("encoder unavailable in committed prefix")
            model = learner.engine.classifier
            head = head_hash(model)
            if "head" in entry:
                model.Wh[:], model.bh[:] = node.log[index].value["head"]
            model.set_encoder_weights(decode(node.log[index].value, self.template))
            if (self.method.personalize and head_hash(model) != head) or entry["checksum"] != self.aggregator.checksum(
                    model.get_encoder_weights()):
                raise AssertionError("invalid encoder installation")
        deltas = {peer: float(np.sqrt(sum(np.square(self.reports[peer].encoder_weights[k]
                                                     - decoded[k]).sum() for k in decoded)))
                  for peer in self.reports}
        return dict(index=index, contributors=sorted(self.reports), checksum=entry["checksum"],
                    payload_bytes=len(base64.b64decode(entry["data"])),
                    encoder_delta_l2=deltas,
                    aggregation_weights={peer: self.aggregator.aggregation_weight(report)
                                         for peer, report in self.reports.items()},
                    samples={peer: report.sample_count for peer, report in self.reports.items()},
                    error=max(float(np.max(np.abs(decoded[k]-weights[k]))) for k in weights))


def training_inputs():
    return [[collect(TRAIN_SEEDS[5*i+j], [case]) for j, case in enumerate(cases)]
            for i, cases in enumerate(TRAIN_CASES)]


def fit(method, data, validation):
    arm = next(a for a in ARMS if a.name == method.learner)
    options = replace(arm.learning, adapt=arm.learning.adapt and method.adapt, drift=method.drift)
    learners = [OnlineLearner(FastLoopNodeEngine(), options) for _ in data]
    exchange = Exchange(method, learners) if method.share and arm.aggregation != "local" else None
    installs, histories = [], []
    for step, blocks in enumerate(zip(*data, strict=True), 1):
        for learner, rows in zip(learners, blocks, strict=True):
            visible = [{k:r[k] for k in ("started_ms", "resolved_ms", "label", "weight", "features")}
                       for r in rows]
            histories.append(online(learner, rows if arm.oracle else visible, arm.oracle))
        if exchange:
            before = [predict(l.engine, v).tolist() for l,v in zip(learners,validation,strict=True)]
            exchange.send_reports(blocks, step)
            info = exchange.commit()
            info.update(before=before, after=[predict(l.engine, v).tolist()
                                              for l,v in zip(learners,validation,strict=True)])
            installs.append(info)
    traffic = exchange.network.traffic() if exchange else dict(protocol_bytes=0, ml_bytes=0,
                                                               application_bytes=0, total_bytes=0)
    for learner in learners:
        learner.aggregation_attempts = len(installs)
        learner.encoder_commits = len(installs)
        learner.encoder_installs = len(installs)
    return learners, dict(installs=installs, histories=histories, traffic=traffic,
                          counts=[l.engine.class_counts.tolist() for l in learners],
                          replay_updates=[l.replays for l in learners],
                          ready=[l.engine.is_ready for l in learners])


def copies(learners):
    result = []
    for learner in learners:
        old = learner.engine
        new = FastLoopNodeEngine(detector=deepcopy(old.detector))
        new.classifier.Wh[:] = old.classifier.Wh
        new.classifier.bh[:] = old.classifier.bh
        new.classifier.set_encoder_weights(old.classifier.get_encoder_weights())
        new.trained_labels = old.trained_labels
        new.class_counts[:] = old.class_counts
        new._boost_remaining = old._boost_remaining
        copy = OnlineLearner(new, learner.options)
        copy.history = deepcopy(learner.history)
        copy.replays = learner.replays
        for field in ("aggregation_attempts", "encoder_commits", "encoder_installs"):
            setattr(copy, field, getattr(learner, field, 0))
        result.append(copy)
    return result
