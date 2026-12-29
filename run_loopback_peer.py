"""Local UDP adapter for a bounded one-way outage and witness observation."""
import json
import os
from pathlib import Path
import threading
import time

from physical_testbed.node import parse_args
from physical_testbed.config import load_lab_config
from physical_testbed.runtime import PhysicalNodeRuntime
from physical_testbed.store import schedule_access
from src.core.types import MessageType


def read_outage(path):
    """Read only a complete atomic schedule, retrying Windows sharing races."""
    for attempt in range(8):
        try:
            with schedule_access(path):
                snapshot = path.read_text(encoding='utf8')
            event = json.loads(snapshot)
            targets = event['to'] if isinstance(event['to'], list) else [event['to']]
            if (not isinstance(event['from'], str) or not targets
                    or any(not isinstance(target, str) for target in targets)
                    or type(event['start']) is not int or type(event['end']) is not int
                    or event['end'] <= event['start']):
                raise ValueError('invalid outage schedule')
            return event, targets
        except (PermissionError, OSError, json.JSONDecodeError):
            if attempt == 7:
                raise
            time.sleep(.003)


def outage_sender(runtime, path, send):
    seen_schedule=False

    def transmit(msg):
        nonlocal seen_schedule
        try:
            if seen_schedule or path.exists():
                event, recipients = read_outage(path)
                seen_schedule=True
                now=time.monotonic_ns()
                if (msg.sender_id==event['from'] and msg.receiver_id in recipients
                        and event['start']<=now<event['end']):
                    runtime.logger.write('emulated_drop',runtime.clock.now_ms,
                                         target=msg.receiver_id,kind=msg.msg_type.name,
                                         fault_id=event.get('id'))
                    return False
        except FileNotFoundError:
            if seen_schedule:
                runtime.logger.write('scenario_read_failure',runtime.clock.now_ms,
                                     error_type='FileNotFoundError')
                return False
        except (PermissionError, OSError, ValueError, KeyError) as error:
            runtime.logger.write('scenario_read_failure',runtime.clock.now_ms,
                                 error_type=type(error).__name__)
            return False
        sent=send(msg)
        if sent and os.environ.get('DUAL_LOOP_VALIDATION_ENCODER'):
            from physical_testbed.transport import encode_message
            runtime.logger.write('udp_sent',runtime.clock.now_ms,kind=msg.msg_type.name,
                                 size=len(encode_message(msg)))
        return sent

    return transmit


def witness_observer(runtime, observe):
    def receive(msg):
        if observe is not None:
            observe(msg)
        if msg.msg_type is MessageType.WITNESS_RESP:
            runtime.logger.write('witness_reply',runtime.clock.now_ms,
                                 witness_id=msg.sender_id,target=msg.payload.get('target'),
                                 alive=msg.payload.get('target_alive'),boot=msg.payload.get('target_boot_id'))
    return receive


def attach(runtime, directory):
    if any(n.host!='127.0.0.1' for n in runtime.config.nodes):
        raise ValueError('emulation requires loopback addresses')
    send=runtime.network.send
    observe=runtime.node.protocol_observer
    path=directory/'outage.json'

    runtime.network.send=outage_sender(runtime, path, send)
    if observe is not None:
        runtime.node.protocol_observer=witness_observer(runtime, observe)
    def stop_learning():
        if (directory / 'drain-learning').exists():
            runtime.learning.drain()
        else:
            runtime.clock.call_later(100, stop_learning)

    runtime.clock.call_later(100, stop_learning)
    if os.environ.get('DUAL_LOOP_VALIDATION_ENCODER'):
        from validation_encoder import publish
        publish(runtime,os.environ['DUAL_LOOP_VALIDATION_ENCODER'])


if __name__=='__main__':
    args=parse_args()
    runtime=PhysicalNodeRuntime(load_lab_config(args.config),args.node_id,args.run_id,args.seed)
    attach(runtime,Path(os.environ['DUAL_LOOP_SCENARIO_DIR']))
    try:
        runtime.run(threading.Event(),args.duration)
    finally:
        runtime.close()
