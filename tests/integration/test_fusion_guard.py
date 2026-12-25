from src.partition_guard import fused_alarm

def test_fusion_requires_recent_contact_and_multiple_negative_witnesses():
    samples = [dict(time=i*100,received=i==0,confirmed=False,replies=3,alive=int(i==0)) for i in range(6)]
    assert list(fused_alarm(samples,[False]*6)) == [False]*4+[True]*2
    samples[4]['replies'] = 1
    samples[5]['confirmed'] = True
    assert not any(fused_alarm(samples,[False]*6))
from src.partition_guard import adaptive_fused_alarm

def test_positive_witness_clears_alarm():
    rows = [dict(time=0,received=False,confirmed=False,replies=3,alive=1)]
    assert list(adaptive_fused_alarm(rows,[True])) == [False]

def test_early_alarm_expires_without_baseline_support():
    rows = [dict(time=i*100,received=i==0,confirmed=False,replies=3,alive=int(i==0)) for i in range(32)]
    flags = list(adaptive_fused_alarm(rows,[False]*32))
    assert flags[4:25] == [True]*21
    assert not any(flags[25:])
