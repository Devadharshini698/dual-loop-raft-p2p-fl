"""Snapshot containment and independent readback; no native trial execution."""
import os
from pathlib import Path
import shutil
import uuid
import pytest
from evidence_v21b.archive import index, snapshot, verify_snapshot, sha, load, save, digest
from evidence_v21b import runner


@pytest.fixture
def tree():
    parent=Path('work')/uuid.uuid4().hex
    root=parent/'root space'
    root.mkdir(parents=True)
    (root/'event').write_bytes(b'data')
    yield root
    for p in parent.rglob('*.zip'):
        p.chmod(0o666)
    shutil.rmtree(parent)


@pytest.mark.parametrize('absolute,base',[(True,False),(False,True),(True,True),(False,False)])
def test_pair(tree,absolute,base):
    path=tree/'event'
    assert index([path.absolute() if absolute else path],tree.absolute() if base else tree)=={
        'event':digest(b'data')}


def test_mixed_nested(tree):
    nested=tree/'events'/'inner'/'event'
    nested.parent.mkdir(parents=True)
    nested.write_bytes(b'other')
    record=snapshot(tree/'sealed.zip',[nested.absolute(),tree/'event'],tree)
    assert set(record['files'])=={'event','events/inner/event'}
    verify_snapshot(tree/'sealed.zip',record,tree.absolute())


def test_root_relative_name(tree):
    assert index([Path('event')],tree.absolute())=={'event':sha(tree/'event')}


def test_drive(tree):
    other='Z' if tree.absolute().drive.upper()!='Z:' else 'Y'
    with pytest.raises((ValueError,FileNotFoundError)):
        index([Path(other+':/foreign/sample')],tree)


def test_outside(tree):
    file=tree.parent/'outside'
    file.touch()
    with pytest.raises(ValueError):
        index([file.absolute()],tree)


def test_traversal(tree):
    with pytest.raises(ValueError):
        index([tree/'..'/tree.name/'event'],tree)


def test_link_escape(tree):
    outside=tree.parent/'outside'
    outside.mkdir()
    (outside/'entry').touch()
    link=tree/'junction'
    if os.name=='nt':
        import _winapi
        _winapi.CreateJunction(str(outside.absolute()),str(link.absolute()))
    else:
        link.symlink_to(outside.absolute(),target_is_directory=True)
    try:
        with pytest.raises(ValueError):
            index([link/'entry'],tree)
    finally:
        if link.is_symlink():
            link.unlink()
        else:
            link.rmdir()


def test_duplicate(tree):
    with pytest.raises(ValueError,match='duplicate'):
        snapshot(tree/'x.zip',[tree/'event',(tree/'event').absolute()],tree)
    assert not (tree/'x.zip').exists()


def test_missing(tree):
    with pytest.raises(FileNotFoundError):
        snapshot(tree/'x.zip',[tree/'event',tree/'missing'],tree)


def test_omitted(tree):
    (tree/'expected').touch()
    with pytest.raises(ValueError,match='omitted'):
        snapshot(tree/'x.zip',[tree/'event'],tree,[tree/'expected'])


def test_checksum(tree):
    record=snapshot(tree/'x.zip',[tree/'event'],tree)
    record['files']['event']='0'*64
    with pytest.raises(ValueError):
        verify_snapshot(tree/'x.zip',record,tree)


def test_partial(tree):
    path=tree/'x.zip'
    record=snapshot(path,[tree/'event'],tree)
    path.chmod(0o666)
    path.write_bytes(path.read_bytes()[:15])
    with pytest.raises(ValueError,match='drift'):
        verify_snapshot(path,record,tree)


def test_failure_preserved(tree):
    row=dict(key='example',state='timeout',error='original',previous='parent',writers_closed=True)
    with pytest.raises(RuntimeError,match='original'):
        try:
            raise RuntimeError('original')
        finally:
            runner.finalize(tree,row)
    saved=load(tree/'result.json')
    assert saved['state']=='timeout' and saved['error']=='original' and saved['seal_error']
    assert 'snapshot' not in saved


def test_attempt_structure(tree,monkeypatch):
    monkeypatch.chdir(tree)
    root=Path.cwd()
    monkeypatch.setattr(runner,'EV',root)
    base=Path('results/revision11/11_8b')
    d=root/base/'continuation_v21b/diagnostics/attempt-1/dev-43-smoke-N2'
    event=d/'events/10124-8112f744f70e4e38a3922e7dbf4ed424.jsonl'
    event.parent.mkdir(parents=True)
    raw=base/'smoke-bd8bf00b49'
    raw.mkdir()
    run=Path('work/loopback-39774589')
    run.mkdir(parents=True)
    for p in (event,raw/'record.json',run/'study0.log',d/'launcher.log',d/'ownership.jsonl',d/'started.json'):
        p.touch()
    save(d/'verification.json',dict(raw_hashes={event.as_posix():sha(event)}))
    row=dict(state='verified',verification_sha256=sha(d/'verification.json'),run=run.name,raw=str(raw))
    runner.seal(row,d)
    verify_snapshot(d/'snapshot.zip',row['snapshot'],root)
    assert event.relative_to(root).as_posix() in row['snapshot']['files']
    assert 'work/loopback-39774589/study0.log' in row['snapshot']['files']


def test_sealed_root_independent_of_working_directory(tree,monkeypatch):
    root=tree.absolute()
    nested=root/'work/ev21'
    nested.mkdir(parents=True)
    record=snapshot(root/'verified.zip',[root/'event'],root)
    monkeypatch.chdir(nested)
    verify_snapshot(root/'verified.zip',record,root)
