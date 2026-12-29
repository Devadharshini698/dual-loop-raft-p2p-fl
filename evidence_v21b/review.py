"""V2.1B.1 exception for one identified post-verification archive failure only."""
from .archive import HOME, EV, OUT, OLD, load, need, sha, validate_index, verify_snapshot

REV=OUT/'v21b1'
FIRST=EV/'results/revision11/11_8b/continuation_v21b/diagnostics/attempt-1'
PARENT='e81409651fb67b012f0831209ab06420948a449f4d31b1ea571a835deadabdfe'


def review_first():
    need(sha(OUT/'amendment.json')==PARENT,'parent amendment changed')
    info=load(REV/'revision.json')
    validate_index(HOME,info['audit_files'])
    recovered=load(REV/'retrospective.json')
    need(recovered['snapshot']['files']==load(REV/'before.json'),'incomplete retrospective index')
    verify_snapshot(REV/'attempt-1-retrospective.zip',recovered['snapshot'],HOME)
    d=FIRST/'dev-43-smoke-N2'
    r=load(d/'result.json')
    need(r['attempt']=='ba2099d07f574f2c81d28a5faa5e09fb' and r['state']=='failed_verification'
         and r['previous']==PARENT and r['child_exit']==0 and r['writers_closed']
         and 'error' not in r and 'not in the subpath' in r['seal_error'],'unreviewed failure')
    need(load(d/'terminal.json')==dict(previous=PARENT,result=sha(d/'result.json')),'original terminal')
    v=load(d/'verification.json')
    need(sha(d/'verification.json')==r['verification_sha256'],'original verifier drift')
    validate_index(EV,v['raw_hashes'])
    ref=load(OLD/'43-smoke-N0/verification.json')
    need(v['members']==ref['members'] and v['seed']==ref['seed']==43,'control mismatch')
    report=load(REV/'independent.json')
    need(report['id']==r['attempt'] and report['authorized']==5
         and report['contributions']==report['acknowledgements']==25 and not report['outstanding']
         and not report['win10038'] and not report['flower800'] and report['last_job']['owned']==[],
         'incomplete diagnostic review')
