import numpy as np

from src.rare_guard import RareGuard, sustained_alarm
from src.fault_stream import stream
from src.matched_metrics import transfer


class LowCrash:
    def predict_proba(self, x):
        return np.array([.85, .1, .05])


def test_guard_requires_support_and_margin():
    model = RareGuard(LowCrash())
    x = np.ones(10)
    for label in [0, 0, 1, -1]:
        model.observe(x if label else np.zeros(10), label)
    assert model.predict_proba(x)[1] == .1
    model.observe(x, 1)
    assert model.predict_proba(x)[1] >= .60
    assert model.predict_proba(x*.5)[1] == .1
    assert model.counts.tolist() == [2, 2, 0]


def test_alarm_has_no_label_authority():
    for scenario in ('crash', 'extended_partition'):
        samples, labels, pending, states = stream(301, scenario, guarded=True)
        flags = list(sustained_alarm(samples, [False]*len(samples)))
        assert flags.index(True) == 70
        assert flags[-1] == (scenario == 'crash')
        assert not pending and len(labels) == 1 and labels[0].label == -1


def test_quorum_loss_or_positive_evidence_resets_clock():
    for change in [dict(alive=1), dict(received=True), dict(replies=1)]:
        samples = [dict(time=i*100, received=False, alive=0, replies=3) for i in range(60)]
        samples[29].update(change)
        assert not any(sustained_alarm(samples, [False]*60))


def test_rare_paired_inputs():
    a,b = [transfer(300,m) for m in ('Audit','Prototype')]
    assert np.array_equal(np.sum(a['matrix'],axis=1), np.sum(b['matrix'],axis=1))
    for row in (a, b):
        support = np.sum(row['matrix'], axis=1)
        assert 0 <= row['actions'] <= support[1]
        assert 0 <= row['false_actions'] <= support[0] + support[2]
        assert row['recall'] == row['matrix'][1][1] / support[1]
