from hashlib import sha256

from fastapi.testclient import TestClient

from server.app import app
from server.sim_bridge import ObservatoryBridge


def advance(bridge, ticks):
    for _ in range(ticks):
        frame = bridge.set_playback("step")
    return frame


def test_visual_clock_and_reference_paths():
    bridge = ObservatoryBridge()
    assert not bridge.playing and bridge.tick()["tick"] == 0
    for scenario in ("ambiguous", "leader", "drift", "isolation"):
        bridge.set_playback("play")
        initial = bridge.reset(scenario)
        assert initial["tick"] == 0 and not initial["playing"]
        for _ in range(64):
            s = advance(bridge, 1)
            assert {x["kind"] for x in s["standard_links"]} <= {"heartbeat", "drop"}
            assert {x["type"] for x in s["standard_raft"]["links"]} <= {"HEARTBEAT", "DROPPED"}
            if scenario != "ambiguous":
                assert not any(x["kind"] in {"witness", "reply"} for x in s["links"])
            if scenario == "isolation" and 3 <= s["tick"] < 21:
                assert all(l["kind"] == "drop" for l in s["links"])
        if scenario == "isolation":
            label = s["dual_loop"]["self_labeler"]
            assert label["resolved_label"] == "UNRESOLVED" and not label["witness_ack"]


def test_witness_direction_and_direct_link_restoration():
    b = ObservatoryBridge()
    start = advance(b,4)
    assert start["links"][-1] == dict(source="node-1",target="node-4",kind="witness")
    assert not start["dual_loop"]["self_labeler"]["witness_ack"]
    reply = advance(b,4)
    assert reply["dual_loop"]["self_labeler"]["witness_ack"]
    assert reply["links"][-1] == dict(source="node-4",target="node-1",kind="reply")
    assert advance(b,5)["links"][1]["kind"] == "drop"
    assert all(l["kind"] == "heartbeat" for l in advance(b,1)["links"])


def test_leader_outage_successor_and_rejoin():
    b = ObservatoryBridge()
    b.reset("leader")
    advance(b,3)
    for _ in range(3):
        s = advance(b,1)
        assert s["leader"] is None and s["nodes"][0]["status"] == "crashed"
        assert all(l["kind"] == "drop" for l in s["links"] + s["standard_links"])
    s = advance(b,1)
    assert s["term"] == 8 and s["leader"] == "node-2"
    assert s["nodes"][0]["status"] == "rejoining" and s["nodes"][0]["boot_id"] == 5
    assert len(s["standard_links"]) == 3
    final = advance(b,6)
    assert final["nodes"][0]["role"]=="follower" and final["nodes"][0]["boot_id"] == 5
    for links in [final["links"],final["standard_links"]]:
        assert len(links)==4 and all(l["source"]=="node-2" for l in links)
        assert dict(source="node-2",target="node-1",kind="heartbeat") in links
    advance(b,1)
    assert not any(x.sender_id=="node-1" and x.sent_at>=200 for x in b.network.records)
    assert any(x.sender_id=="node-2" and x.receiver_id=="node-1" and x.delivered for x in b.network.records)


def test_controls_and_recorded_identity():
    with TestClient(app) as api:
        result = api.post("/api/scenario/drift").json()
        assert not result["playing"] and result["tick"] == 0
        def control(action, **args):
            return api.post("/api/control",json=dict(action=action,**args)).json()
        assert control("speed",speed=2)["speed"] == 2
        assert control("step",ticks=10)["virtual_ms"] == 500
        assert control("play")["playing"]
        assert not control("pause")["playing"]
        assert control("reset")["tick"] == 0
        example = api.get("/api/identity-example").json()
        key = (example["session"], example["round"], example["base"], example["client"])
        assert example["contribution_id"] == sha256(str(key).encode()).hexdigest()
        assert example["samples"] == 90 and len(example["digest"]) == 64
