"""Regression for consecutive failure recovery through committed Flower receipts."""
from run_raft_fl_independent import Trial


def test_interrupted_fl_replays_exact_committed_model():
    row=Trial(380100,'consecutive leaders','adaptive','original').run()
    assert row['crashes']==2
    assert row['failovers']==2
    assert row['completed']==3 and row['exact']
    assert row['applied']==12
    assert row['traffic_bytes']>row['encoder_bytes']>0
