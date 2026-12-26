"""Virtual time, deterministic messaging, and scheduled fault injection."""

from __future__ import annotations

import heapq
from collections import defaultdict
from collections.abc import Callable
from copy import deepcopy
from math import isfinite

from .sim_faults import LinkProfile, link_effect, validate
from .streams import PacketStreams, generator
from .types import DeliveryRecord, FaultEvent, FaultType, Message


Callback = Callable[[], None]
Receiver = Callable[[Message], None]


class VirtualClock:
    """Monotonic millisecond clock driven by a stable event queue."""

    def __init__(self) -> None:
        self.now_ms = 0.0
        self._queue: list[tuple[float, int, int, Callback]] = []
        self._sequence = 0

    def call_at(self, timestamp_ms: float, callback: Callback, *, priority: int = 0) -> None:
        if not isfinite(timestamp_ms) or timestamp_ms < self.now_ms:
            raise ValueError("cannot schedule an event in the past")
        self._sequence += 1
        heapq.heappush(self._queue, (float(timestamp_ms), priority, self._sequence, callback))

    def call_later(self, delay_ms: float, callback: Callback) -> None:
        if delay_ms < 0:
            raise ValueError("delay must be non-negative")
        self.call_at(self.now_ms + delay_ms, callback)

    def advance_to(self, timestamp_ms: float, max_events: int | None = None) -> int:
        if not isfinite(timestamp_ms) or timestamp_ms < self.now_ms:
            raise ValueError("virtual time is monotonic")
        count = 0
        while self._queue and self._queue[0][0] <= timestamp_ms:
            if max_events is not None and count >= max_events:
                break
            when, _, _, callback = heapq.heappop(self._queue)
            self.now_ms = when
            callback()
            count += 1
        if not self._queue or self._queue[0][0] > timestamp_ms:
            self.now_ms = float(timestamp_ms)
        return count

    def run(self, max_events: int | None = None) -> int:
        count = 0
        while self._queue and (max_events is None or count < max_events):
            when = self._queue[0][0]
            count += self.advance_to(when, 1)
        return count


class SimNetwork:
    """Seeded message bus with link faults and persistent incarnations."""

    def __init__(self, clock: VirtualClock, seed: int = 42) -> None:
        self.clock = clock
        self.seed = seed
        self.rng = generator(seed, "network_auxiliary")
        self.packets = PacketStreams(seed)
        self._holds = defaultdict(set)
        self._base = {}
        self._shifts = defaultdict(dict)
        self.default_link = LinkProfile()
        self.links: dict[tuple[str, str], LinkProfile] = {}
        self.receivers: dict[str, Receiver] = {}
        self.reboot_hooks: dict[str, Callable[[int], None]] = {}
        self.boot_ids: dict[str, int] = {}
        self.crashed: set[str] = set()
        self.faults: list[FaultEvent] = []
        self.records: list[DeliveryRecord] = []

    def register(self, node_id: str, receiver: Receiver,
                 on_reboot: Callable[[int], None] | None = None) -> None:
        self.receivers[node_id] = receiver
        self.boot_ids.setdefault(node_id, 0)
        if on_reboot is not None:
            self.reboot_hooks[node_id] = on_reboot

    def set_link(self, source: str, target: str, mean_ms: float = 10.0,
                 sigma_ms: float = 0.0, loss_ratio: float = 0.0) -> None:
        edge = (source, target)
        self._base[edge] = LinkProfile(mean_ms, sigma_ms, loss_ratio)
        self._refresh_profile(edge)

    def _refresh_profile(self, edge):
        base = self._base.get(edge, self.default_link)
        values = dict(mean_ms=base.mean_ms, sigma_ms=base.sigma_ms, loss_ratio=base.loss_ratio)
        for shift in self._shifts.get(edge, {}).values():
            values.update(shift)
        self.links[edge] = LinkProfile(**values)

    def add_fault(self, event: FaultEvent) -> None:
        validate(event, self.clock.now_ms)
        event = deepcopy(event)
        token = len(self.faults)
        self.faults.append(event)
        if event.start_time == event.end_time:
            return
        if event.fault_type in (FaultType.DRIFT_SHIFT, FaultType.NODE_CRASH):
            if event.start_time == self.clock.now_ms:
                self._boundary(event, token, True)
            else:
                self.clock.call_at(event.start_time, lambda: self._boundary(event, token, True), priority=-2)
            self.clock.call_at(event.end_time, lambda: self._boundary(event, token, False), priority=-1)

    def _boundary(self, event, token, starting):
        if event.fault_type == FaultType.DRIFT_SHIFT:
            edge = event.target_nodes[:2]
            if starting:
                self._shifts[edge][token] = event.params
            else:
                del self._shifts[edge][token]
            self._refresh_profile(edge)
            return
        for node in dict.fromkeys(event.target_nodes):
            if starting:
                self._holds[node].add(token)
                self.crashed.add(node)
            else:
                self._holds[node].discard(token)
                if not self._holds[node]:
                    self._recover(node)

    def active_faults(self, timestamp_ms: float | None = None) -> tuple[FaultEvent, ...]:
        now = self.clock.now_ms if timestamp_ms is None else timestamp_ms
        return tuple(f for f in self.faults if f.start_time <= now < f.end_time)

    def send(self, message: Message) -> bool:
        now = self.clock.now_ms
        edge = (message.sender_id, message.receiver_id)
        profile = self.links.get(edge, self.default_link)
        blocked, delay, loss = link_effect(self.active_faults(), edge)
        key = self.packets.key(message, now)
        record = DeliveryRecord(*edge, now, None, False)
        self.records.append(record)
        if edge[0] in self.crashed:
            record.transmitted = False
            return self._drop(record, "sender_crashed")
        if edge[1] in self.crashed:
            return self._drop(record, "receiver_crashed_at_send")
        if blocked:
            return self._drop(record, "link_drop")
        if self.packets.loss(key, max(profile.loss_ratio, loss)):
            return self._drop(record, "packet_loss")
        latency = self.packets.latency(key, profile.mean_ms, profile.sigma_ms)
        record.scheduled_at = now + latency + delay
        self.clock.call_at(record.scheduled_at, lambda: self._deliver(message, record))
        return True

    def _drop(self, record, reason):
        record.dropped, record.reason = True, reason
        record.dropped_at = self.clock.now_ms
        return False

    def crash_node(self, node_id: str) -> None:
        self._holds[node_id].add(None)
        self.crashed.add(node_id)

    def reboot_node(self, node_id: str) -> int:
        self._holds[node_id].discard(None)
        if self._holds[node_id] or node_id not in self.crashed:
            return self.boot_ids.get(node_id, 0)
        return self._recover(node_id)

    def _recover(self, node_id):
        self.crashed.discard(node_id)
        self.boot_ids[node_id] = self.boot_ids.get(node_id, 0) + 1
        hook = self.reboot_hooks.get(node_id)
        if hook is not None:
            hook(self.boot_ids[node_id])
        return self.boot_ids[node_id]

    def _deliver(self, message: Message, record: DeliveryRecord) -> None:
        if message.receiver_id in self.crashed:
            self._drop(record, "receiver_crashed_in_transit")
            return
        receiver = self.receivers.get(message.receiver_id)
        if receiver is None:
            self._drop(record, "unregistered_receiver")
            return
        record.delivery_at = self.clock.now_ms
        receiver(message)

    def accounting(self, start=0):
        records = self.records[start:]
        return dict(attempts=len(records), transmitted=sum(r.transmitted for r in records),
                    scheduled=sum(r.scheduled_at is not None for r in records),
                    delivered=sum(r.delivered for r in records), dropped=sum(r.dropped for r in records),
                    pending=sum(r.pending for r in records),
                    transit_drops=sum(r.dropped and r.scheduled_at is not None for r in records))
