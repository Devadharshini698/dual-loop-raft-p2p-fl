"""Single-host Flower manifest ingress. Called on the existing Raft clock."""
import json
from pathlib import Path
from src.core.types import Role


def submit_pending(node, directory):
    if node.role is not Role.LEADER:
        return
    for path in sorted(Path(directory).glob('*.json')):
        try:
            manifest=json.loads(path.read_text(encoding='utf8'))
            submit_manifest(node,manifest)
        except (OSError,ValueError,KeyError,TypeError):
            # A bad local request must not interrupt the peer's event loop.
            continue


def submit_manifest(node, manifest):
    if node.role is not Role.LEADER or manifest.get('type')!='flower_round':
        return
    session,round_id=manifest['session'],manifest['round']
    if not isinstance(session,str) or not session or type(round_id) is not int or round_id<1:
        raise ValueError('invalid Flower round')
    previous=0
    for index,entry in enumerate(node.log):
        value=entry.value
        if not isinstance(value,dict) or value.get('type')!='flower_round' or value.get('session')!=session:
            continue
        if index<=node.commit_index:
            previous=max(previous,value['round'])
        if value['round']==round_id:
            if value!=manifest or index<=node.commit_index or entry.term==node.current_term:
                return
    if previous+1==round_id:
        # A current-term copy is the same operation and commits the inherited prefix.
        node.propose(manifest)
