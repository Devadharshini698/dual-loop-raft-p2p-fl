"""Durable handoff from the native ServerApp to a trusted loopback Raft cluster."""
import base64
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import time
import uuid

from flwr.common import Parameters,parameters_to_ndarrays
from flwr.server.strategy.aggregate import aggregate
from .receipts import contribution_record,digest_arrays


def normalize(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)


def manifest_for(context, records):
    return dict(type='flower_round',session=context['receipt_session'],
                round=context['receipt_round'],base=context['receipt_base'],aggregation='fedavg-v1',
                contributions=[{k:r[k] for k in ('client','contribution_id','digest','samples')}
                               for r in records])


class ManifestCommit:
    def __init__(self, checkpoint, inbox, state_dir, timeout=25):
        self.checkpoint=checkpoint
        self.inbox=Path(inbox)
        self.states=Path(state_dir)
        if not self.inbox.is_absolute() or not self.states.is_absolute():
            raise ValueError('manifest paths must be absolute')
        self.timeout=timeout
        if not self.states.is_dir():
            raise ValueError('Raft state directory is missing')
        with closing(checkpoint._connect()) as db:
            db.execute('CREATE TABLE IF NOT EXISTS staged_round (session TEXT, round INTEGER, '
                       'manifest TEXT, payloads TEXT, PRIMARY KEY(session,round))')
            db.commit()

    def verify_checkpoint(self):
        saved=self.checkpoint.load()
        if saved is None:
            return
        rid=saved[0]
        with closing(self.checkpoint._connect()) as db:
            row=db.execute('SELECT base FROM completed_round WHERE experiment=? AND round=?',
                           (self.checkpoint.experiment,rid)).fetchone()
        if row is None:
            raise ValueError('checkpoint lacks a durable round journal')
        context=dict(receipt_session=self.checkpoint.experiment,receipt_round=rid,receipt_base=row[0])
        staged=self.load(context)
        if staged is None or self.committed(staged[0]) is None:
            raise ValueError('checkpoint lacks an authoritative Raft manifest')
        manifest,records=staged
        if manifest_for(context,self.checkpoint.load_receipts(rid))!=manifest:
            raise ValueError('checkpoint contribution set differs from committed manifest')
        if digest_arrays(self.aggregate(context,manifest,records))!=digest_arrays(saved[3]):
            raise ValueError('checkpoint model differs from committed contributions')

    def load(self, context):
        with closing(self.checkpoint._connect()) as db:
            row=db.execute('SELECT manifest,payloads FROM staged_round WHERE session=? AND round=?',
                           (context['receipt_session'],context['receipt_round'])).fetchone()
        if row is None:
            slot=hashlib.sha256(normalize([context['receipt_session'],context['receipt_round']]).encode()).hexdigest()
            if (self.inbox/f'{slot}.json').exists() or any(
                (entry['session'],entry['round'])==(context['receipt_session'],context['receipt_round'])
                for _,_,entry in self.committed_entries()
            ):
                raise ValueError('manifest exists but the durable contribution payloads are missing')
            return None
        manifest,payloads=map(json.loads,row)
        if manifest!=manifest_for(context,payloads):
            raise ValueError('staged manifest or base conflicts with current round')
        return manifest,payloads

    def stage(self, context, records):
        manifest=manifest_for(context,records)
        with closing(self.checkpoint._connect()) as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('INSERT OR IGNORE INTO staged_round VALUES (?,?,?,?)',
                       (manifest['session'],manifest['round'],normalize(manifest),normalize(records)))
            db.commit()
        saved=self.load(context)
        if saved[0]!=manifest:
            raise ValueError('conflicting contribution set for staged round')
        return saved

    def committed_entries(self):
        for path in self.states.glob('*.json'):
            try:
                state=json.loads(path.read_text(encoding='utf8'))
            except (OSError,ValueError):
                continue
            if state.get('snapshot'):
                raise ValueError('compacted Raft state cannot prove Flower commitment')
            for index,(term,entry) in enumerate(state.get('log',[])[:state.get('commit_index',-1)+1]):
                if isinstance(entry,dict) and entry.get('type')=='flower_round':
                    yield index,term,entry

    def committed(self, manifest):
        matches=[]
        for index,term,entry in self.committed_entries():
            if (entry['session'],entry['round'])==(manifest['session'],manifest['round']):
                if entry!=manifest:
                    raise ValueError('conflicting committed Flower manifest')
                matches.append((index,term))
        return min(matches) if matches else None

    def authorize(self, manifest):
        self.inbox.mkdir(parents=True,exist_ok=True)
        key=hashlib.sha256(normalize([manifest['session'],manifest['round']]).encode()).hexdigest()
        path=self.inbox/f'{key}.json'
        temporary=self.inbox/f'{uuid.uuid4().hex}.tmp'
        try:
            with temporary.open('w',encoding='utf8') as stream:
                stream.write(normalize(manifest))
                stream.flush()
                os.fsync(stream.fileno())
            try:
                if os.name=='nt':
                    os.rename(temporary,path)
                else:
                    os.link(temporary,path)
            except FileExistsError:
                if json.loads(path.read_text(encoding='utf8'))!=manifest:
                    raise ValueError('conflicting Raft request')
        finally:
            temporary.unlink(missing_ok=True)
        deadline=time.monotonic()+self.timeout
        while time.monotonic()<deadline:
            committed=self.committed(manifest)
            if committed is not None:
                return committed
            time.sleep(.05)
        raise TimeoutError('Flower manifest not quorum committed')

    def aggregate(self, context, manifest, records):
        from types import SimpleNamespace
        updates=[]
        if not records or len({r['client'] for r in records})!=len(records):
            raise ValueError('missing payloads or duplicate committed client')
        for row in records:
            tensors=[base64.b64decode(t,validate=True) for t in row['tensors']]
            params=Parameters(tensors=tensors,tensor_type='numpy.ndarray')
            check=contribution_record(SimpleNamespace(parameters=params,num_examples=row['samples'],
                                      metrics=dict(context,contributor_id=row['client'])),context)
            if check is None or any(check[k]!=row[k] for k in ('contribution_id','digest')):
                raise ValueError('committed contribution payload digest mismatch')
            arrays=parameters_to_ndarrays(params)
            self.checkpoint._validate(arrays)
            updates.append((arrays,row['samples']))
        if manifest_for(context,records)!=manifest:
            raise ValueError('incompatible committed payloads')
        return aggregate(updates)
