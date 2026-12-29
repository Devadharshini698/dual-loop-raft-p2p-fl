"""Exact additive probes for the isolated MR copy. No edits in the parent."""
from pathlib import Path


def insert(src,anchor,body):
    if src.count(anchor)!=1:
        raise ValueError(anchor)
    return src.replace(anchor,body)


def client(s):
    s=insert(s,'        saved = None','''        from . import journal
        journal.LOCAL=config.get('evidence_local')
        journal.emit('FIT_BEGIN',config['receipt_round'],client=self.node_id)
        saved = None''')
    s=insert(s,'        if "authority" in config:', '''        journal.emit("FIT_VIEW",config["receipt_round"],client=self.node_id,metrics=metrics,
                     replay=saved is not None,blocked=config.get("blocked"),relay=config.get("relay"),
                     train_digest=digest_arrays([self.x_train,self.y_train]),model_digest=digest_arrays(self.get_parameters()))
        if "authority" in config:''')
    return insert(s,'        return float(-np.log(selected).mean()),', '''        journal.emit("EVALUATED",config.get("receipt_round", config.get("evidence_local")),
                     client=self.node_id,split=split,count=len(y),accuracy=accuracy)
        return float(-np.log(selected).mean()),''')


def server(s):
    s=insert(s,'        instructions = super().configure_fit', '''        journal.emit("DISPATCH",logical_round)
        instructions = super().configure_fit''')
    s=insert(s,'    def aggregate_fit(','''    def _record_rejection(self,context,reason,selected,failures):
        journal.emit("REJECTED",context["receipt_round"],reason=reason,selected=len(selected),
                     failures=len(failures))
        return None, {"raft_gate": reason, "accepted_updates": len(selected)}

    def aggregate_fit(''')
    return insert(s,'            return None, {"raft_gate": reason, "accepted_updates": len(selected)}',
                  '            return self._record_rejection(context,reason,selected,failures)')


def delivery(s):
    s=insert(s,"    route = 'direct'",'''    journal.emit("DIRECT_ATTEMPT",metrics["receipt_round"],token=token,blocked=blocked,
                 port=config["closed_port"] if blocked else port)
    route = 'direct\'''')
    s=insert(s,"        print('DIRECT_FAILED',",'''        journal.emit("DIRECT_FAILURE",metrics["receipt_round"],token=token,error=type(exc).__name__)
        print('DIRECT_FAILED',''')
    s=insert(s,"        if config['relay']:",'''        if config['relay']:
            journal.emit("RELAY_ATTEMPT",metrics["receipt_round"],token=token,port=config['relay'])''')
    return insert(s,"                print('RELAY_FAILED',",'''                journal.emit("RELAY_FAILURE",metrics["receipt_round"],token=token,error=type(failure).__name__)
                print('RELAY_FAILED',''')


def wire(s):
    s=insert(s,'def send(stream, message):','def send(stream, message, request=None):')
    s=insert(s,'    stream.sendall(frame)', '''    stream.sendall(frame)
    from . import journal
    context=request if request is not None else message
    rid=context.get("round") or context["body"]["metrics"]["receipt_round"]
    journal.emit("FRAME_SENT",rid,token=context.get("token",context.get("id")),
                 route=context["route"],reply=request is not None,size=len(frame),
                 frame_sha=journal.hashlib.sha256(frame).hexdigest())''')
    s=insert(s,'            reply = self.server.process(receive(self.request))','''            incoming=receive(self.request)
            reply = self.server.process(incoming)''')
    s=insert(s,'                send(self.request, reply)','                send(self.request, reply, incoming)')
    return insert(s,'        print("RELAY_INGRESS",','''        from . import journal
        journal.emit("RELAY_IN",message["body"]["metrics"]["receipt_round"],token=token)
        print("RELAY_INGRESS",''')


PROBES={'client_app.py':client,'server_app.py':server,'contribution_transport.py':wire,'native_delivery.py':delivery}


def adapt(name,data):
    p=Path(name)
    if p.parent.as_posix()=='flowerapp/dual_loop_flower' and p.name in PROBES:
        s=data.decode('utf-8-sig').replace('\r\n','\n')
        result=PROBES[p.name](s)
        compile(result,name,'exec')
        return result.encode()
    return data
