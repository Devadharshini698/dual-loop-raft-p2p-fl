"""Length-framed local application transport for a single forwarding hop."""
import json
import socket
import socketserver
import struct
import time

MAX_FRAME = 1024 * 1024
TIMEOUT = 3.0


def read_exact(stream, size, deadline):
    data = bytearray()
    while len(data) < size:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("frame deadline exceeded")
        stream.settimeout(remaining)
        chunk = stream.recv(size - len(data))
        if not chunk:
            raise EOFError("partial frame")
        data.extend(chunk)
    return bytes(data)


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def receive(stream):
    deadline = time.monotonic() + TIMEOUT
    length, = struct.unpack("!I", read_exact(stream, 4, deadline))
    if not 0 < length <= MAX_FRAME:
        raise ValueError("invalid frame length")
    message = json.loads(read_exact(stream, length, deadline), object_pairs_hook=unique_keys)
    if not isinstance(message, dict):
        raise ValueError("expected object")
    return message


def send(stream, message):
    payload = json.dumps(message, sort_keys=True, separators=(",", ":"),
                         allow_nan=False).encode("utf8")
    if not 0 < len(payload) <= MAX_FRAME:
        raise ValueError("invalid frame length")
    frame = struct.pack("!I", len(payload)) + payload
    stream.settimeout(TIMEOUT)
    stream.sendall(frame)
    import os
    print('FRAME', os.getpid(), time.monotonic_ns(), message.get('route','ack'),
          len(frame), message.get('token',message.get('pending','')), flush=True)
    return len(frame)


def exchange(port, message, after_send=None):
    with socket.create_connection(("127.0.0.1", port), TIMEOUT) as stream:
        send(stream, message)
        if after_send:
            after_send()
        return receive(stream)


class LocalEndpoint(socketserver.ThreadingMixIn, socketserver.TCPServer):
    def process_request(self, request, client_address):
        if not self.slots.acquire(False):
            self.shutdown_request(request)
            return
        super().process_request(request, client_address)

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()

    def __init__(self, port, process):
        import threading
        self.slots = threading.BoundedSemaphore(12)
        self.process = process
        super().__init__(("127.0.0.1", port), RequestHandler)


class RequestHandler(socketserver.BaseRequestHandler):
    def handle(self):
        try:
            reply = self.server.process(receive(self.request))
            if reply is not None:
                send(self.request, reply)
        except (OSError, EOFError, ValueError, KeyError, TypeError):
            return


def run_relay(port, authority_port, study=None):
    if port == authority_port:
        raise ValueError("relay and authority endpoints coincide")

    def forward(message):
        if message.get("route") != "via_relay":
            raise ValueError("unexpected relay request")
        from hashlib import sha256
        import os
        token = sha256(json.dumps(message["body"], sort_keys=True, separators=(",", ":"),
                                  allow_nan=False).encode()).hexdigest()
        print("RELAY_INGRESS", os.getpid(), token, time.monotonic_ns(), flush=True)
        if study:
            from .recovery_study import trigger
            rid = message['body']['metrics']['receipt_round']
            trigger(study,'C4',rid)
        response = exchange(authority_port, {**message, "route": "forwarded"})
        if study:
            trigger(study,'C5',rid)
        print("RELAY_EGRESS_ACK" , os.getpid(), token, response, time.monotonic_ns(), flush=True)
        return response

    with LocalEndpoint(port, forward) as endpoint:
        endpoint.serve_forever()
