"""Local UDP adapter for a bounded one-way outage and witness observation."""
import json
import os
from pathlib import Path
import threading
import time

from physical_testbed.node import parse_args
from physical_testbed.config import load_lab_config
from physical_testbed.runtime import PhysicalNodeRuntime
from src.core.types import MessageType


def attach(runtime, directory):
    if any(n.host!='127.0.0.1' for n in runtime.config.nodes):
        raise ValueError('emulation requires loopback addresses')
    send=runtime.network.send
    observe=runtime.node.protocol_observer
    path=directory/'outage.json'

    def transmit(msg):
        if path.exists():
            event=json.loads(path.read_text())
            now=time.monotonic_ns()
            recipients = event['to'] if isinstance(event['to'], list) else [event['to']]
            if (msg.sender_id==event['from'] and msg.receiver_id in recipients
                    and event['start']<=now<event['end']):
                runtime.logger.write('emulated_drop',runtime.clock.now_ms,
                                     target=msg.receiver_id,kind=msg.msg_type.name)
                return False
        sent=send(msg)
        if sent and os.environ.get('DUAL_LOOP_VALIDATION_ENCODER'):
            from physical_testbed.transport import encode_message
            runtime.logger.write('udp_sent',runtime.clock.now_ms,kind=msg.msg_type.name,
                                 size=len(encode_message(msg)))
        return sent

    def receive(msg):
        observe(msg)
        if msg.msg_type is MessageType.WITNESS_RESP:
            runtime.logger.write('witness_reply',runtime.clock.now_ms,
                                 witness_id=msg.sender_id,target=msg.payload.get('target'),
                                 alive=msg.payload.get('target_alive'),boot=msg.payload.get('target_boot_id'))

    runtime.network.send=transmit
    runtime.node.protocol_observer=receive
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
