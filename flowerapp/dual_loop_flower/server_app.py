"""Flower ServerApp rejecting stale or minority Raft-term updates."""

from __future__ import annotations

from collections import Counter
import math

from flwr.app import Context
from flwr.compat.server import ServerAppComponents
from flwr.server import ServerApp, ServerConfig
from flwr.server.strategy import FedAvg
from flwr.common import ndarrays_to_parameters, parameters_to_ndarrays
from .checkpoint import RoundCheckpoint
from .manifest_commit import ManifestCommit
from .receipts import deduplicate, digest_arrays


def _signature(metrics):
    try:
        signature = int(metrics.get("raft_term", -1)), str(metrics.get("raft_leader", ""))
    except (TypeError, ValueError):
        return None
    return signature if signature[0] >= 0 and signature[1] else None


def distinct_voter_signature(results, minimum):
    """Count a Raft status source once, regardless of client multiplicity."""
    views = {}
    for _, result in results:
        voter = result.metrics.get('raft_voter_id')
        signature = _signature(result.metrics)
        if isinstance(voter, str) and voter and signature is not None:
            views.setdefault(voter, set()).add(signature)
    signatures = [next(iter(values)) for values in views.values() if len(values) == 1]
    if not signatures:
        return None
    newest = max(term for term, _ in signatures)
    accepted, count = Counter(s for s in signatures if s[0] == newest).most_common(1)[0]
    return accepted if count >= minimum else None


class RaftGatedFedAvg(FedAvg):
    def __init__(self, *args, min_agreeing_peers=3, checkpoint=None, manifest_commit=None, **kwargs):
        self.study = {}
        self.collector = None
        self.checkpoint = checkpoint
        self.manifest_commit = manifest_commit
        self.receipt_context = None
        self.completed_round = 0
        saved = checkpoint.load() if checkpoint is not None else None
        if saved is not None:
            kwargs['initial_parameters'] = ndarrays_to_parameters(saved[3])
        super().__init__(*args, **kwargs)
        self.min_agreeing_peers = int(min_agreeing_peers)
        if self.min_agreeing_peers <= 0:
            raise ValueError("min_agreeing_peers must be positive")
        self.round_offset = saved[0] if saved else 0
        self.completed_round = self.round_offset
        self.accepted_term = saved[1] if saved else -1
        self.accepted_leader = saved[2] if saved else ""

    def configure_fit(self, server_round, parameters, client_manager):
        logical_round = self.round_offset + server_round
        if self.study and logical_round != self.completed_round + 1:
            print("FIT_DEFERRED", server_round, logical_round, self.completed_round, flush=True)
            return []
        instructions = super().configure_fit(server_round, parameters, client_manager)
        if isinstance(self.checkpoint, RoundCheckpoint):
            self.receipt_context = dict(receipt_session=self.checkpoint.experiment,
                                        receipt_round=logical_round,
                                        receipt_base=digest_arrays(parameters_to_ndarrays(parameters)))
            if self.collector:
                if self.study:
                    blocked = self.study['schedule'].get(str(self.receipt_context['receipt_round']), [])
                    self.collector.config.update(blocked=','.join(f'node{i}' for i in blocked))
                self.collector.begin(self.receipt_context)
            for _,instruction in instructions:
                if self.collector:
                    instruction.config = {**instruction.config, **self.collector.config}
                instruction.config = {**instruction.config,**self.receipt_context}
        return instructions

    def _eligible_updates(self, results):
        accepted = distinct_voter_signature(results, self.min_agreeing_peers)
        if accepted is None:
            return None, [], 'no_consensus'
        stale = accepted[0] < self.accepted_term
        conflict = (accepted[0] == self.accepted_term and self.accepted_leader
                    and accepted[1] != self.accepted_leader)
        if stale or conflict:
            return None, [], 'stale_term' if stale else 'leader_conflict'
        selected = [item for item in results if _signature(item[1].metrics) == accepted]
        if len(selected) < self.min_fit_clients:
            return None, selected, 'insufficient_consistent_clients'
        return accepted, selected, None

    def aggregate_fit(self, server_round, results, failures):
        self._describe_failures(server_round,failures)
        receipts, duplicates = [], 0
        context = self.receipt_context
        if context is not None:
            if (context['receipt_round'] != self.completed_round+1
                    or context['receipt_round'] != self.round_offset+server_round):
                return None, {"raft_gate": "round_out_of_order", "accepted_updates": 0}
            if self.manifest_commit is not None:
                staged = self.manifest_commit.load(context)
                if staged is not None:
                    return self._complete_manifest(context, staged, duplicates)
            if self.collector:
                results = self.collector.collect(results)
            results,receipts,duplicates = deduplicate(results,context,self.checkpoint._validate)
            if results is None:
                return None, {"raft_gate": "invalid_contribution", "accepted_updates": 0}
        accepted, selected, reason = self._eligible_updates(results)
        if reason:
            return None, {"raft_gate": reason, "accepted_updates": len(selected)}
        if self.manifest_commit is not None:
            if not selected or (failures and not self.accept_failures):
                return None, {"raft_gate": "aggregation_failed", "accepted_updates": 0}
            records = [r for r in receipts if tuple(r['signature'][:2])==accepted]
            self._study_event('C6',context)
            return self._complete_manifest(context, self.manifest_commit.stage(context,records), duplicates)
        parameters, metrics = super().aggregate_fit(server_round, selected, failures)
        if parameters is None:
            return None, {"raft_gate": "aggregation_failed", "accepted_updates": 0}
        if context is not None:
            accepted_receipts = [r for r in receipts if tuple(r['signature'][:2])==accepted]
            self.checkpoint.save(context['receipt_round'], *accepted,
                                 parameters_to_ndarrays(parameters),
                                 base=context['receipt_base'], receipts=accepted_receipts)
            self.completed_round = context['receipt_round']
        elif self.checkpoint is not None:
            self.checkpoint.save(self.round_offset + server_round, *accepted,
                                 parameters_to_ndarrays(parameters))
        self.accepted_term, self.accepted_leader = accepted
        metrics = dict(metrics or {})
        metrics.update({"raft_gate": "accepted", "raft_term": accepted[0],
                        "raft_leader": accepted[1], "accepted_updates": len(selected)})
        metrics.update({'duplicate_contributions_received': duplicates} if context is not None else {})
        return parameters, metrics

    def _describe_failures(self, rid, failures):
        for failure in failures:
            error = failure[1].status if isinstance(failure,tuple) else failure
            print("FIT_FAILURE", rid, type(error).__name__, str(error)[:500], flush=True)

    def _study_event(self, point, context):
        if self.study:
            from .recovery_study import trigger
            trigger(self.study,point,context['receipt_round'])

    def _complete_manifest(self, context, staged, duplicates):
        manifest,records=staged
        if len(records) < self.min_fit_clients:
            return None, {"raft_gate": "insufficient_consistent_clients",
                          "accepted_updates": len(records)}
        self._study_event('C7',context)
        arrays=self.manifest_commit.aggregate(context,manifest,records)
        self._study_event('C8',context)
        index,term=self.manifest_commit.authorize(manifest)
        self._study_event('C9',context)
        accepted_term,leader=records[0]['signature'][:2]
        self.checkpoint.save(context['receipt_round'],accepted_term,leader,arrays,
                             base=context['receipt_base'],receipts=records)
        self._study_event('C10',context)
        if self.collector:
            from .native_delivery import verify_completed
            verify_completed(self.checkpoint, context, records)
        self.completed_round=context['receipt_round']
        self.accepted_term,self.accepted_leader=accepted_term,leader
        return ndarrays_to_parameters(arrays),dict(
            raft_gate="manifest_committed", raft_commit_index=index,
            raft_manifest_term=term, accepted_updates=len(records),
            duplicate_contributions_received=duplicates)


def aggregate_accuracy(metrics):
    """Weight valid client accuracies by their evaluation sample counts."""
    splits = {values.get("split") for _, values in metrics}
    if len(splits) > 1 or not splits <= {None, "validation", "test"}:
        raise ValueError("mixed or invalid evaluation partitions")
    valid = []
    for count, values in metrics:
        accuracy = values.get("accuracy")
        if (isinstance(count, int) and count > 0
                and isinstance(accuracy, (int, float))
                and math.isfinite(accuracy) and 0 <= accuracy <= 1):
            valid.append((count, accuracy))
    total = sum(count for count, _ in valid)
    if not total:
        return {}
    result = {"accuracy": sum(n * a for n, a in valid) / total}
    if splits != {None}:
        result["split"] = splits.pop()
    return result


def configure_delivery(strategy, run, committer, checkpoint):
    mode = run.get("delivery-mode", "N0")
    if mode not in ("N0", "N1", "N2"):
        raise ValueError("unknown native delivery mode")
    if mode != "N0":
        from .native_delivery import Collector
        if committer is None:
            raise ValueError("native delivery requires manifest authorization")
        strategy.collector = Collector(int(run["delivery-port"]),
                                       int(run["relay-port"]) if mode == "N2" else 0,
                                       run["blocked-client"], int(run["refusal-port"]), checkpoint)
        strategy.collector.fault = run.get("delivery-fault", "")
        if run.get('study-directory'):
            import json
            from pathlib import Path
            directory = Path(run['study-directory'])
            strategy.study = json.loads((directory/'schedule.json').read_text())
            strategy.collector.config.update(study_dir=str(directory),study=strategy.study['study'],
                                             study_seed=int(run["seed"]))


def training_requirements(run):
    """Resolve generic minima or validate the opt-in study contract before opening SQLite."""
    from pathlib import Path

    study = run.get("five-client-study", False)
    if type(study) is not bool:
        raise ValueError("five-client-study must be a boolean")
    if not study:
        reports = int(run["min-agreeing-peers"])
        return reports, int(run.get("min-training-clients", 0)) or reports
    for key, expected in (("min-agreeing-peers", 3), ("min-training-clients", 5),
                          ("num-partitions", 5), ("feature-count", 6), ("samples-per-peer", 90)):
        if type(run.get(key)) is not int or run[key] != expected:
            raise ValueError(f"five-client-study requires {key}={expected}")
    if not isinstance(run.get("experiment-id"), str) or not run["experiment-id"].strip():
        raise ValueError("five-client-study requires an experiment-id")
    paths = []
    for key in ("checkpoint-path", "manifest-inbox", "raft-state-directory"):
        value = run.get(key)
        if not isinstance(value, str) or not Path(value).is_absolute():
            raise ValueError(f"five-client-study requires an absolute {key}")
        paths.append(Path(value).resolve())
    checkpoint, inbox, states = paths
    if len(set(paths)) != 3 or checkpoint in states.parents or checkpoint in inbox.parents:
        raise ValueError("study storage paths conflict")
    if not states.is_dir() or (inbox.exists() and not inbox.is_dir()):
        raise ValueError("invalid Raft state directory or manifest inbox")
    if checkpoint.exists() and not checkpoint.is_file():
        raise ValueError("checkpoint-path must name a database file")
    for path in (inbox, checkpoint):
        parent = next((p for p in path.parents if p.exists()), None)
        if parent is None or not parent.is_dir():
            raise ValueError("study storage parent must be a directory")
    return 3, 5


def server_fn(context: Context) -> ServerAppComponents:
    run = context.run_config
    minimum, clients = training_requirements(run)
    path = str(run.get('checkpoint-path', ''))
    checkpoint = (RoundCheckpoint(path, str(run['experiment-id']), int(run['feature-count']))
                  if path else None)
    if clients < minimum:
        raise ValueError('training clients must cover the required distinct Raft views')
    inbox,states=run.get("manifest-inbox",""),run.get("raft-state-directory","")
    if bool(inbox)!=bool(states) or (inbox and checkpoint is None):
        raise ValueError("manifest mode requires both directories and a checkpoint")
    committer=ManifestCommit(checkpoint,inbox,states) if inbox else None
    if committer is not None:
        committer.verify_checkpoint()
    rounds = int(run["num-rounds"])
    def evaluation_config(round_id):
        final = round_id == rounds and run.get("final-test", True)
        config = {"split": "test" if final else "validation"}
        if strategy.collector and strategy.completed_round == strategy.round_offset + round_id:
            import json
            if strategy.study:
                config['study_dir'] = strategy.study['study_dir']
                config['study'] = strategy.study['study']
            rows = checkpoint.load_receipts(strategy.completed_round)
            config.update(authority=strategy.collector.config['authority'],
                          receipt_round=strategy.completed_round, session=checkpoint.experiment,
                          receipts=json.dumps({r['client']:[r['contribution_id'], r['digest']] for r in rows}))
        return config

    strategy = RaftGatedFedAvg(
        checkpoint=checkpoint, manifest_commit=committer,
        fraction_fit=1.0, fraction_evaluate=1.0,
        min_fit_clients=clients, min_evaluate_clients=clients,
        min_available_clients=clients, min_agreeing_peers=minimum,
        fit_metrics_aggregation_fn=lambda rows: {"training_examples": sum(n for n, _ in rows)},
        evaluate_metrics_aggregation_fn=aggregate_accuracy,
        on_evaluate_config_fn=evaluation_config,
        on_fit_config_fn=lambda _: {"learning_rate": float(run["learning-rate"]),
                                    "local_epochs": int(run["local-epochs"])},
    )
    configure_delivery(strategy, run, committer, checkpoint)
    return ServerAppComponents(strategy=strategy,
                               config=ServerConfig(num_rounds=rounds))


app = ServerApp(server_fn=server_fn)
