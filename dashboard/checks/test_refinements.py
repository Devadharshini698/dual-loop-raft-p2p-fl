"""12.5 illustrative state and browser contract tests. No research run."""
from fastapi.testclient import TestClient
import pytest

from server.app import app, clients
from server.sim_bridge import ObservatoryBridge


def history(name):
    demo = ObservatoryBridge()
    return [demo.reset(name)] + [demo.set_playback("step") for _ in range(64)]


def roles(frame, key):
    return [(node["role"], node["term"]) for node in frame[key]]


def test_local_timeout_and_message_arrivals():
    states = history("ambiguous")
    std = [roles(s, "standard_nodes") for s in states]
    assert std[5][2] == ("follower", 7)
    assert std[6] == std[10] == [("leader",7),("follower",7),("candidate",8),
                                 ("follower",7),("follower",7)]
    assert std[11][0] == ("follower",8)
    assert not states[11]["standard_links"]
    assert std[12][2] == ("leader",8) and std[12][4] == ("follower",7)
    assert std[13][4] == ("follower",8)
    assert all(x["source"]=="node-3" for x in states[14]["standard_links"])
    assert all(roles(s,"nodes")[0]==("leader",7) for s in states)
    assert any("steps down" in e["title"] for e in states[11]["ledger"])


@pytest.mark.parametrize("scenario", ["ambiguous","leader","isolation","drift"])
def test_monotone_terms_and_distinct_ballots(scenario):
    previous = {}
    for s in history(scenario):
        for view,channel in (("nodes","dual_loop"),("standard_nodes","standard_raft")):
            assert len([n for n in s[view] if n["role"]=="leader"]) <= 1
            for n,contract in zip(s[view], s[channel]["nodes"], strict=True):
                key = view,n["id"]
                assert n["term"] == contract["term"] >= previous.get(key,7)
                if n["role"]=="candidate":
                    assert n["term"]==8
                previous[key]=n["term"]
        e=s["election"]
        if e is not None:
            assert e["required"] == e["voters"]//2+1 == 3
            assert e["won"] == (len(set(e["votes"])) >= 3)
            assert all(a["kind"] in ("request","grant") for a in e["arrows"])
        if scenario in ("isolation","drift"):
            assert not e and all(t==7 for t in previous.values())


def test_successor_uses_majority_and_former_leader_follows():
    s=history("leader")
    assert s[4]["leader"] is None and s[5]["leader"] is None
    assert s[6]["election"]["votes"]==[2]
    assert {a["target"] for a in s[6]["election"]["arrows"]}=={"node-3","node-4","node-5"}
    assert all(a["source"]=="node-2" and a["kind"]=="request" for a in s[6]["election"]["arrows"])
    assert s[7]["election"]["votes"]==[2,3,4]
    assert [(a["source"],a["target"],a["kind"]) for a in s[7]["election"]["arrows"]]==[
        ("node-3","node-2","grant"),("node-4","node-2","grant")]
    for key in ("standard_nodes","nodes"):
        assert roles(s[6],key)[1]==("candidate",8)
        assert roles(s[7],key)[1]==("leader",8)
        assert roles(s[7],key)[0]==("rejoining",7)
        assert roles(s[8],key)[4]==("follower",8)
        assert all(roles(frame,key)[0]==("follower",8) for frame in s[13:])
    assert s[7]["nodes"][0]["boot_id"]==5 and s[3]["nodes"][0]["boot_id"]==4


def test_reply_is_a_local_report_not_a_vote():
    s=history("ambiguous")
    assert s[4]["links"][-1]==dict(source="node-1",target="node-4",kind="witness")
    assert s[8]["links"][-1]==dict(source="node-4",target="node-1",kind="reply")
    assert s[8]["dual_loop"]["self_labeler"]["peer_id"]=="node-3"
    assert not s[8]["election"]["both"] and s[8]["election"]["votes"]==[3]
    assert s[8]["dual_loop"]["planner_and_fl"]["recommended_timeout_ms"] <= 2000
    assert [i for i,r in enumerate(s) if r["feature_available"][8]]==[8]
    assert s[8]["features"][8]["value"]==1


def test_distinct_scores_and_telemetry_sources():
    s=history("drift")
    assert not any(s[0]["feature_available"]) and s[0]["live_alarm"] is None
    assert all(len(t["features"])==len(t["feature_available"])==10 for t in s)
    assert s[4]["timeline"][-1]["accuracy"] is None
    assert s[5]["timeline"][-1]["accuracy"] is not None
    assert s[20]["probabilities"]["crash"]==.08
    assert s[20]["live_alarm"]["raw_score"]!=s[20]["probabilities"]["crash"]
    assert any(t["live_alarm"]["active"] and t["live_alarm"]["raw_score"]<.60
               for t in history("isolation")[1:])


def test_websocket_milestones_and_cleanup():
    with TestClient(app) as api, api.websocket_connect("/ws/observatory") as ws:
        # The lifespan broadcasts unchanged paused snapshots independently of commands.
        def after_step(previous, ticks):
            ws.send_json(dict(action="step", ticks=ticks))
            for _ in range(8):
                frame = ws.receive_json()
                if frame == previous:
                    continue
                assert frame["scenario"] == "leader"
                assert frame["tick"] == previous["tick"] + ticks
                return frame
            pytest.fail("Only duplicate frames received after step")

        initial = ws.receive_json()
        ws.send_json(dict(action="load_preset", preset_id="preset_3_handover"))
        for _ in range(8):
            start = ws.receive_json()
            if start["scenario"] == "leader" and start["tick"] == 0:
                break
            assert start == initial
        else:
            pytest.fail("Missing initial leader scenario frame")
        candidate = after_step(start, 6)
        assert candidate["election"]["votes"] == [2]
        assert after_step(candidate, 1)["election"]["won"]
    assert not clients
