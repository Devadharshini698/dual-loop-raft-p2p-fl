"""Absolute-index log suffix and deterministic application snapshots."""
import copy
import hashlib
import json
from src.core.types import LogEntry


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def reduce_value(state, value, index):
    if not isinstance(value, dict):
        raise ValueError('compaction requires typed application commands')
    kind = value.get('type')
    if kind in ('put', 'delete') and isinstance(value.get('key'), str):
        if kind == 'put':
            state['kv'][value['key']] = copy.deepcopy(value['value'])
        else:
            state['kv'].pop(value['key'], None)
    elif kind == 'encoder_version':
        state['encoder'] = dict(index=index, value=copy.deepcopy(value))
        state['encoder_count'] += 1
    else:
        raise ValueError(f'unsupported snapshot command: {kind}')


def validate_snapshot(snapshot):
    if not isinstance(snapshot, dict) or set(snapshot) != {'index', 'term', 'state', 'prefix_hash', 'digest'}:
        raise ValueError('invalid snapshot fields')
    body = {k: v for k, v in snapshot.items() if k != 'digest'}
    if len(canonical(snapshot)) > 32000 or hashlib.sha256(canonical(body)).hexdigest() != snapshot['digest']:
        raise ValueError('snapshot size or checksum invalid')
    if any(type(snapshot[k]) is not int or snapshot[k] < 0 for k in ('index', 'term')):
        raise ValueError('invalid snapshot position')
    prefix = snapshot['prefix_hash']
    if not isinstance(prefix, str) or len(prefix) != 64 or len(bytes.fromhex(prefix)) != 32:
        raise ValueError('invalid prefix hash')
    state = snapshot['state']
    if (not isinstance(state, dict) or set(state) != {'kv', 'encoder', 'encoder_count'}
            or not isinstance(state['kv'], dict) or type(state['encoder_count']) is not int
            or state['encoder_count'] < 0):
        raise ValueError('invalid snapshot state')
    encoder = state['encoder']
    if encoder is not None and (not isinstance(encoder, dict) or set(encoder) != {'index', 'value'}
            or type(encoder['index']) is not int or not 0 <= encoder['index'] <= snapshot['index']
            or not isinstance(encoder['value'], dict) or encoder['value'].get('type') != 'encoder_version'):
        raise ValueError('invalid encoder state')


class SnapshotLog:
    """len and integer access use logical indices; iteration yields retained entries."""
    def __init__(self, entries=(), snapshot=None):
        if snapshot is not None:
            validate_snapshot(snapshot)
        self.snapshot = copy.deepcopy(snapshot)
        self.entries = list(entries)
        self.base = snapshot['index'] if snapshot else -1

    def __len__(self):
        return self.base + 1 + len(self.entries)

    def __iter__(self):
        return iter(self.entries)

    def __getitem__(self, index):
        if isinstance(index, slice):
            start = self.base + 1 if index.start is None else index.start
            stop = len(self) if index.stop is None else index.stop
            if start <= self.base or index.step not in (None, 1):
                raise IndexError('compacted log prefix is not available')
            return self.entries[max(0, start-self.base-1):max(0, stop-self.base-1)]
        if index < 0:
            index += len(self)
        if index == self.base and self.snapshot:
            return LogEntry(self.snapshot['term'], None)
        if not self.base < index < len(self):
            raise IndexError('log index unavailable')
        return self.entries[index-self.base-1]

    def __setitem__(self, index, values):
        if not isinstance(index, slice) or index.stop is not None or index.step is not None:
            raise TypeError('only suffix replacement is supported')
        if not self.base < index.start <= len(self):
            raise IndexError('cannot replace compacted log prefix')
        self.entries[index.start-self.base-1:] = values

    def append(self, value):
        self.entries.append(value)

    def prefix_checksum(self, end=None):
        end = len(self)-1 if end is None else end
        if end < self.base or end >= len(self):
            raise IndexError('checksum index unavailable')
        digest = self.snapshot['prefix_hash'] if self.snapshot else '0' * 64
        for index in range(self.base+1, end+1):
            entry = self[index]
            digest = hashlib.sha256(bytes.fromhex(digest) + canonical([entry.term, entry.value])).hexdigest()
        return digest

    def compacted(self, through):
        if not self.base < through < len(self):
            raise ValueError('invalid compaction index')
        state = (copy.deepcopy(self.snapshot['state']) if self.snapshot else
                 {'kv': {}, 'encoder': None, 'encoder_count': 0})
        for index in range(self.base+1, through+1):
            reduce_value(state, self[index].value, index)
        body = dict(index=through, term=self[through].term, state=state,
                    prefix_hash=self.prefix_checksum(through))
        snapshot = dict(body, digest=hashlib.sha256(canonical(body)).hexdigest())
        return SnapshotLog(self[through+1:], snapshot)
