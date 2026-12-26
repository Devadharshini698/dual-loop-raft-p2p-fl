"""Wire validation for learned reports and committed shared encoders."""
import hashlib
import math
import base64

import numpy as np

from src.ml.slow_loop import EncoderReport, SlowFederatedAggregator
from src.ml.compact_encoder import pack_exact
from .snapshot_log import canonical


SHAPES = {"W1": (10, 16), "b1": (16,), "W2": (16, 8), "b2": (8,)}
INITIAL = "initial"


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def weights_of(payload):
    raw = (SlowFederatedAggregator.decode(payload) if "format" in payload
           else payload["encoder_weights"])
    if not isinstance(raw, dict) or raw.keys() != SHAPES.keys():
        raise ValueError("invalid shared parameter names")
    weights = {}
    for name, shape in SHAPES.items():
        array = np.asarray(raw[name])
        if (array.shape != shape or array.dtype.kind not in "iuf"
                or not np.isfinite(array).all()):
            raise ValueError(f"invalid {name}")
        weights[name] = array.astype(float)
    if SlowFederatedAggregator.checksum(weights) != payload["checksum"]:
        raise ValueError("encoder checksum mismatch")
    return weights


def serialize(weights):
    return dict(encoder_weights={name: array.tolist() for name, array in weights.items()},
                checksum=SlowFederatedAggregator.checksum(weights))


def make_report(engine, node, base, count, confidence):
    if not 0 < count <= engine.trained_labels:
        raise ValueError("a report requires new local training")
    return dict(node_id=node.node_id, boot=node.boot_id, term=node.current_term,
                base=base, samples=count, total=engine.trained_labels,
                classes=engine.class_counts.tolist(), confidence=confidence / count,
                drift=engine.drift_score, **serialize(engine.classifier.get_encoder_weights()))


def parse_report(payload, sender, boot, term, base):
    if not isinstance(payload, dict) or set(payload) != {
            "node_id", "boot", "term", "base", "samples", "total", "classes",
            "confidence", "drift", "encoder_weights", "checksum"}:
        raise ValueError("invalid report fields")
    if (payload["node_id"] != sender or payload["base"] != base or
            any(type(payload[k]) is not int for k in ("boot", "term", "samples", "total"))
            or payload["boot"] != boot or payload["term"] != term):
        raise ValueError("invalid report identity, term or version")
    classes = payload["classes"]
    count, total = payload["samples"], payload["total"]
    if (not isinstance(classes, list) or len(classes) != 3
            or any(type(n) is not int or n < 0 for n in classes)
            or sum(classes) != total or not 0 < count <= total <= 2**53):
        raise ValueError("inconsistent training counts")
    if any(type(payload[k]) not in (int, float) or not math.isfinite(payload[k])
           for k in ("confidence", "drift")):
        raise ValueError("invalid training metadata")
    report = EncoderReport(sender, weights_of(payload), payload["confidence"],
                           payload["drift"], count, np.asarray(classes) / total)
    SlowFederatedAggregator.aggregation_weight(report)
    return report


def version(weights, base, reports):
    sources = [{key: report[key] for key in ("node_id", "boot", "term", "samples",
                "total", "classes", "confidence", "drift", "checksum")} for report in reports]
    value = dict(type="encoder_version", schema=1, base=base, sources=sources,
                 checksum=SlowFederatedAggregator.checksum(weights), format="lossless",
                 data=base64.b64encode(pack_exact(weights)).decode("ascii"))
    return dict(value, version_id=digest(value))


def validate_version(value, node):
    body = {k: v for k, v in value.items() if k != "version_id"}
    if (value.get("schema") != 1 or value.get("format") != "lossless"
            or value.get("version_id") != digest(body)
            or not isinstance(value["base"], str)):
        raise ValueError("invalid encoder version")
    members = set(node.peers) | {node.node_id}
    sources = value["sources"]
    ids = [source["node_id"] for source in sources]
    if len(ids) < node.majority or len(ids) != len(set(ids)) or not set(ids) <= members:
        raise ValueError("invalid encoder contributors")
    for source in sources:
        if (type(source["samples"]) is not int or type(source["total"]) is not int
                or not 0 < source["samples"] <= source["total"]
                or len(source["classes"]) != 3 or any(type(n) is not int or n < 0 for n in source["classes"])
                or sum(source["classes"]) != source["total"]
                or not 0 < source["confidence"] <= 1 or not 0 <= source["drift"] <= 1
                or any(type(source[k]) is not int or source[k] < 0 for k in ("term", "boot"))):
            raise ValueError("invalid committed training metadata")
    return weights_of(value)
