import numpy as np
from src.ml.compact_encoder import pack, unpack, diagnosis


def test_encoder_quantization_error():
    w = {'x':np.linspace(-3,3,1000), 'b':np.zeros(8)}
    payload = pack(w)
    restored = unpack(payload)
    assert len(payload) < w['x'].nbytes
    np.testing.assert_allclose(restored['x'],w['x'],atol=3/65534)
    np.testing.assert_array_equal(restored['b'],w['b'])


def test_ambiguous_alarm_abstains():
    item = dict(received=False,alive=0,replies=1)
    assert diagnosis(True,item) == 'uncertain'
    item['replies']=2
    assert diagnosis(True,item) == 'suspected crash'
    item['alive']=1
    assert diagnosis(True,item) == 'reachable'
