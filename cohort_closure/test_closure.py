import pytest
from pathlib import Path
import json,xml.etree.ElementTree as ET
from cohort_closure.stats import interval, matched, describe

BASE=Path('results/revision11/11_8b/closure_v21c')
rows=json.loads((BASE/'audit.json').read_text())['trials']


def test_denominators():
    assert len(rows)==len({r['key'] for r in rows})==25
    assert [r['key'] for r in rows if r['state']!='verified']==['43-smoke-N2']
    assert sum(r['rounds'] for r in rows)==121
    assert sum(r['memberships'] for r in rows if r['arm'].startswith('C'))==375


def test_no_imputation():
    pairs=list(matched(rows))
    assert len(pairs)==20
    assert all((x['difference_s'] is None)==(x['seed']==43) for x in pairs)
    assert all(x['trial'][:2]==x['reference'][:2] for x in pairs)


def test_score():
    assert interval(5,5)[0]==pytest.approx(.56552,abs=.0001)
    assert interval(0,5)[1]==pytest.approx(.43448,abs=.0001)
    assert describe([1,2,3])['sd']==1


def test_progress():
    for r in rows:
        if r['arm'].startswith('C'):
            assert r['old_pid']!=r['new_pid'] and r['old_boot']!=r['new_boot']
            assert r['exit_code']==86 and r['trigger_round']==2
            assert r['next_round']==r['restored']+1 and r['exit_to_progress_s']>=r['restart_to_progress_s']>0


def test_svg():
    assert len(list(BASE.glob('*.svg')))==4
    for path in BASE.glob('*.svg'):
        assert ET.parse(path).getroot().tag.endswith('svg')

