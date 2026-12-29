"""Trusted loopback only. No authentication or encryption."""
import base64
import hashlib
import json
import threading
import time
import numpy as np
from . import journal
from .receipts import contribution_record
from types import SimpleNamespace
from flwr.common import Parameters, ndarrays_to_parameters
from .contribution_transport import LocalEndpoint, exchange

KEYS = ('receipt_session','receipt_round','receipt_base')


def fingerprint(body):
    wire = json.dumps(body, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    return hashlib.sha256(wire).hexdigest()


def deliver(arrays, count, metrics, config):
    params = ndarrays_to_parameters(arrays)
    if config.get('study_dir'):
        from .recovery_study import remember, trigger
        remember(config,metrics,params,count)
    body = dict(metrics=metrics, count=count,
                tensors=[base64.b64encode(t).decode('ascii') for t in params.tensors])
    token = fingerprint(body)
    body['version'] = 1
    token = fingerprint(body)
    journal.LOCAL=config.get("evidence_local")
    journal.transport("CLIENT_SUBMITTED",body,token,"outbound",
                      SimpleNamespace(metrics=metrics,parameters=params,num_examples=count))
    port = config['authority']
    blocked = metrics['node_id'] in config['blocked'].split(',')
    def sent():
        if config.get('study_dir'):
            trigger(config,'C2',metrics['receipt_round'],metrics['node_id'])
    route = 'direct'
    try:
        reply = exchange(config['closed_port'] if blocked else port,
                         dict(route=route, body=body, token=token), sent)
    except (OSError, EOFError) as exc:
        print('DIRECT_FAILED', token, repr(exc), flush=True)
        route = 'missing'
        reply = {}
        if config['relay']:
            try:
                reply = exchange(config['relay'], dict(route='via_relay', body=body, token=token))
            except (OSError, EOFError) as failure:
                print('RELAY_FAILED', token, repr(failure), flush=True)
                return [], 0, dict(token=token, route='missing', contributor_id=metrics['node_id'])
            route = 'forwarded'
    if route != 'missing' and reply != dict(pending=token):
        raise ValueError('invalid provisional response')
    if config.get('study_dir') and route == 'forwarded':
        trigger(config,'C3',metrics['receipt_round'],metrics['node_id'])
    print('CONTROL', metrics['node_id'], token, route, flush=True)
    return [], 0, dict(token=token, route=route, contributor_id=metrics['node_id'])


class Collector:
    def __init__(self, port, relay, blocked, closed_port, checkpoint=None):
        self.checkpoint = checkpoint
        self.config = dict(authority=port, relay=relay, blocked=blocked, closed_port=closed_port)
        self.lock = threading.Lock()
        self.fault = ''
        self.closed = False
        self.context = None
        self.pending = {}
        self.endpoint = LocalEndpoint(port, self.receive)
        self.worker = threading.Thread(target=self.endpoint.serve_forever, daemon=True)
        self.worker.start()

    def close(self):
        self.endpoint.shutdown()
        self.endpoint.server_close()
        self.worker.join()


    def begin(self, context):
        with self.lock:
            self.context = dict(context)
            self.pending.clear()
            self.deadline = time.monotonic() + 120

    def receive(self, message):
        if message.get("route") == "receipt":
            return self.lookup(message)
        route, body = message['route'], message['body']
        token = fingerprint(body)
        with self.lock:
            if self.context is None or route not in ('direct','forwarded'):
                raise ValueError('closed round or invalid route')
            if route == 'forwarded' and not self.config['relay']:
                raise ValueError('relay disabled')
            metrics = body['metrics']
            if any(metrics[k] != self.context[k] for k in KEYS):
                raise ValueError('context mismatch')
            if metrics['node_id'] != metrics['contributor_id']:
                raise ValueError('identity mismatch')
            if route == 'direct' and metrics['node_id'] in self.config['blocked'].split(','):
                raise ValueError('direct path disabled')
            if len(self.pending) >= 32 and token not in self.pending:
                raise ValueError('round capacity')
            if time.monotonic() > self.deadline:
                raise ValueError('expired')
            if body.get('version') != 1 or token != message.get('token'):
                raise ValueError('bad version or digest')
            journal.transport("CONTRIBUTION_RECEIVED",body,token,route)
            validate(body, self.checkpoint.feature_count if self.checkpoint else 6)
            if any(old['metrics']['node_id'] == metrics['node_id'] and key != token
                   for key,(old,_) in self.pending.items()):
                raise ValueError('conflicting contribution')
            stored, arrivals = self.pending.setdefault(token, (body, []))
            if len(arrivals) >= 2:
                raise ValueError("arrival budget exceeded")
            arrivals.append(route)
            journal.transport("CONTRIBUTION_VALIDATED",body,token,route)
            print('RECEIVED', token, route, flush=True)
        if route == 'direct' and metrics['node_id'] == 'node1':
            if self.fault == 'lost':
                print('ACK_DROPPED', token, flush=True)
                return None
            if self.fault == 'race':
                time.sleep(3.3)
        return dict(pending=token)

    def lookup(self, request):
        if self.checkpoint is None or request["session"] != self.checkpoint.experiment:
            raise ValueError("invalid receipt session")
        rid = request["round"]
        if type(rid) is not int or rid < 1:
            raise ValueError("invalid receipt round")
        records = self.checkpoint.load_receipts(rid)
        for row in records:
            if row["client"] == request["client"]:
                if row["digest"] != request["digest"] or row["contribution_id"] != request["id"]:
                    return {"state":"rejected"}
                return {"state":"committed","id":row["contribution_id"],"digest":row["digest"]}
        return {"state":"unknown"}

    def collect(self, controls):
        with self.lock:
            pending, self.pending, self.context = self.pending, {}, None
        output = []
        for proxy, control in controls:
            if control.parameters.tensors or control.num_examples != 0:
                raise ValueError('unexpected ordinary model')
            token = control.metrics['token']
            if token not in pending:
                continue
            body, routes = pending[token]
            if body['metrics']['contributor_id'] != control.metrics['contributor_id']:
                raise ValueError('control identity mismatch')
            if len(body['tensors']) != 2:
                raise ValueError('expected two tensors')
            params = Parameters(tensors=[base64.b64decode(t, validate=True) for t in body['tensors']],
                                tensor_type='numpy.ndarray')
            result = SimpleNamespace(parameters=params, num_examples=body['count'],
                                     metrics=body['metrics'])
            journal.transport("CONTRIBUTION_COLLECTED",body,token,routes[0],result)
            print('COLLECTED' , token, sorted(routes), flush=True)
            output.extend((proxy, result) for _ in routes)
        return output


def verify_completed(checkpoint, context, selected):
    keys = ('client','contribution_id','digest')
    def identities(rows):
        return sorted(tuple(r[k] for k in keys) for r in rows)
    saved = checkpoint.load_receipts(context['receipt_round'])
    if identities(saved) != identities(selected):
        raise ValueError('journal mismatch')
    print('DURABLE_RECEIPTS', context['receipt_round'], identities(saved), flush=True)


def validate(body, features):
    metrics = body['metrics']
    if metrics['node_id'] not in {f'node{i}' for i in range(1,6)}:
        raise ValueError('unknown client')
    if type(body['count']) is not int or not 0 < body['count'] < 2**63:
        raise ValueError('invalid examples')
    if len(body['tensors']) != 2:
        raise ValueError('tensor count')
    # Only accept the exact NumPy headers produced for this workload.
    expected = ndarrays_to_parameters([np.zeros((features,3)), np.zeros(3)])
    for encoded, template, size in zip(body['tensors'], expected.tensors, (features*24,24)):
        raw = base64.b64decode(encoded, validate=True)
        if len(raw) != len(template) or raw[:-size] != template[:-size]:
            raise ValueError('tensor type or shape')
        if not np.isfinite(np.frombuffer(raw[-size:], dtype='<f8')).all():
            raise ValueError('nonfinite tensor')
