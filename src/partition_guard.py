"""Experimental independent reachability check, isolated from Raft and training."""
from .core.clock_network import SimNetwork
from .core.types import Message, MessageType


class AlternateProbe:
    """A separate simulated round trip. Only a current response counts."""

    def __init__(self, clock, seed, loss=0., delay=8.):
        self.net = SimNetwork(clock, seed)
        self.confirmed = -1
        self.boot_id = None
        self.adaptive = False
        self.last_request = -1000
        self.first_request = None
        self.request_id = 0
        self.net.register("leader", self.respond)
        self.net.register("observer", self.accept)
        for a,b in (("observer","leader"), ("leader","observer")):
            self.net.set_link(a, b, delay, 1., loss)

    def request(self, tick):
        if self.first_request is None or tick-self.last_request > 500:
            self.first_request = tick
        silence = tick-max(self.confirmed, self.first_request)
        if self.adaptive and silence >= 3000 and self.confirmed < self.first_request and tick-self.last_request < 500:
            return
        self.last_request = tick
        self.request_id += 1
        self.net.send(Message("observer","leader",1,MessageType.WITNESS_REQ,
                              payload={"tick":tick, "request_id": self.request_id}))

    def reset_gap(self):
        self.first_request = None
        self.request_id += 1

    def respond(self, msg):
        self.net.send(Message("leader","observer",1,MessageType.WITNESS_RESP,
                              boot_id=self.net.boot_ids["leader"], payload=msg.payload.copy()))

    def accept(self, msg):
        if (msg.sender_id == "leader" and msg.receiver_id == "observer"
                and msg.msg_type is MessageType.WITNESS_RESP
                and msg.payload.get("request_id") == self.request_id
                and msg.payload.get("tick") == self.last_request
                and self.last_request > self.confirmed and self.first_request is not None
                and self.net.clock.now_ms <= self.last_request + 100):
            self.confirmed = msg.payload["tick"]
            self.boot_id = msg.boot_id


def checked_alarm(samples, original):
    """Suppress alarms for at most 300 ms after a positive alternate reply."""
    until = -1
    for item, alarm in zip(samples, original, strict=True):
        now = item['time']
        if item.get('confirmed', False):
            until = now + 300
        if item['received']:
            until = -1
        yield bool(alarm and not item['received'] and now > until)

def fused_alarm(samples, original):
    """Detect a rapid loss of contact using existing independent observations."""
    last_positive = None
    for item, alarm in zip(samples, original, strict=True):
        now = item["time"]
        if item["received"] or item.get("confirmed"):
            last_positive = now
        recent = last_positive is not None and now-last_positive >= 400
        negative = item["replies"] >= 2 and not item["alive"]
        yield bool(alarm or (recent and negative and not item["received"]
                            and not item.get("confirmed")))

def adaptive_fused_alarm(samples, original):
    """Clear suspicion on positive evidence; preserve early alarms during silence."""
    last_positive = None
    for item, alarm in zip(samples, original, strict=True):
        now = item["time"]
        positive = item["received"] or item.get("confirmed") or item["alive"]
        if positive:
            last_positive = now
        recent = last_positive is not None and 400 <= now-last_positive <= 2400
        negative = item["replies"] >= 2 and not item["alive"]
        yield bool(not positive and (alarm or (recent and negative)))
