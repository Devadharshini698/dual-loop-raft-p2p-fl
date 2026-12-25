from src.ml.confidence_alarm import ConfidenceAlarm


def test_witness_outage_during_silence_resets_on_contact():
    monitor = ConfidenceAlarm()
    def step(t,received,replies):
        return monitor.observe(.01,dict(time=t,received=received,alive=0,replies=replies))['active']
    assert not step(0,True,3)
    assert not step(100,False,1)
    assert step(200,False,3)
    assert not step(300,True,3)
    assert not step(400,False,3)

def test_repeated_alternate_interruptions_extend_hold_until_direct_contact():
    monitor = ConfidenceAlarm(compound="adaptive")
    def step(t, confirmed=False, received=False):
        return monitor.observe(.95, dict(time=t, received=received, alive=0,
                               confirmed=confirmed, replies=3, alternate_boot=int(t>=800)))['active']
    for t in (0,400,800):
        assert not step(t,confirmed=True)
    assert not step(1300)
    assert step(1600)
    assert not step(1700,received=True)
    assert monitor.interruptions == 0

def test_refined_restart_grace_expires():
    monitor = ConfidenceAlarm(compound="refined")
    def observe(t, boot, confirmed=False):
        return monitor.observe(.95, dict(time=t, received=False, alive=0,
                                        replies=3, alternate_boot=boot,
                                        confirmed=confirmed))["active"]
    assert not observe(0,0,True)
    assert not observe(100,1,True)
    assert not observe(900,1)
    assert observe(1000,1)
    assert not observe(6200,1,True)
    assert observe(6700,1)
