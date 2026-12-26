"""Message-driven end-to-end replay of the alarm checkpoints with interrupted Flower rounds."""
import base64
import json
import numpy as np
from src.core.clock_network import VirtualClock
from src.core.raft_node import RaftNode
from src.core.streams import generator, stream_seed
from src.core.types import Message,MessageType,Role,FaultType,FaultEvent
from src.recovery_trace import CountedNetwork
from src.fl.p2p_fl_task import P2PFLTask,make_non_iid_shards,flower_runtime_status
from src.fl.update_receipts import ReplicatedUpdates
from src.ml.features import TelemetryExtractor
from src.ml.confidence_alarm import ConfidenceAlarm
from src.ml.compact_encoder import pack,unpack,pack_exact,unpack_exact
from src.fl.planner_gate import SafeRaftPlanner
from src.evaluation import fit_model
from src.evaluation_protocol import protocol_training
from src.partition_guard import AlternateProbe
from run_flower_network_validation import raw,restore
from run_matched_study import save,interval

POLICIES=('fixed','raw','sustained','alternate','fusion','bounded','calibrated-report','compound','adaptive','refined')
CASES=('consecutive leaders','partition recovery crash','directional burst')


class Meter(CountedNetwork):
    def __init__(self,clock,seed):
        super().__init__(clock,seed)
        self.elections=set()
        self.bytes=0
        self.categories={}
    def send(self,msg):
        category=msg.payload.get('study_kind','raft')
        n=len(json.dumps(dict(sender=msg.sender_id,receiver=msg.receiver_id,term=msg.term,
            kind=msg.msg_type.name,boot=msg.boot_id,index=msg.log_index,log_term=msg.log_term,
            heard=msg.peer_heard_map,payload=msg.payload),separators=(',',':')).encode())+28
        sent = super().send(msg)
        if self.records[-1].transmitted:
            self.bytes+=n
            self.categories[category]=self.categories.get(category,0)+n
        return sent


class Alarm:
    def __init__(self,policy):
        self.policy=policy
        self.monitor=ConfidenceAlarm(compound={'compound':True,'adaptive':'adaptive',
                                               'refined':'refined'}.get(policy,False))
        self.positive=None
        self.silent=None
        self.until=-1
    def step(self,score,s):
        now=s['time']
        positive=s['received'] or s['alive'] or s['confirmed']
        if s['received'] or s['alive'] or s['replies']<2:
            self.silent=None
        elif self.silent is None:
            self.silent=now
        sustained=score>=.60 or (self.silent is not None and now-self.silent>=3000)
        if s['confirmed']:
            self.until=now+300
        if s['received']:
            self.until=-1
        checked=sustained and not s['received'] and now>self.until
        if positive:
            self.positive=now
        age=now-self.positive if self.positive is not None else -1
        fusion=not positive and s['replies']>=2 and age>=400
        if self.policy=='fixed':
            return False
        if self.policy=='raw':
            return score>=.60
        if self.policy=='sustained':
            return sustained
        if self.policy=='alternate':
            return checked
        if self.policy=='fusion':
            return checked or fusion
        if self.policy=='bounded':
            return not positive and (checked or (fusion and age<=2400))
        return self.monitor.observe(score,s)['active']


class Trial:
    def __init__(self,seed,case,policy,mode,incremental=False):
        self.seed,self.case,self.policy,self.mode=seed,case,policy,mode
        self.clock=VirtualClock()
        self.net=Meter(self.clock,seed)
        self.ids=[str(i) for i in range(5)]
        rng=generator(seed,"link_profiles")
        for a in self.ids:
            for b in self.ids:
                if a!=b:self.net.set_link(a,b,float(rng.uniform(9,25)),4,.008)
        self.nodes={i:RaftNode(i,[j for j in self.ids if j!=i],self.clock,self.net,
                              generator(seed,"election",i),heartbeat_interval_ms=40,incremental=incremental) for i in self.ids}
        self.sessions={i:ReplicatedUpdates(n,self.task()) for i,n in self.nodes.items()}
        self.model=fit_model(*protocol_training()[:2], stream_seed(seed,"training"), 2, protocol_training()[2])
        self.template=self.model.get_encoder_weights()
        self.hearts={}
        self.replies={}
        self.probes={}
        self.alarms={}
        self.armed=set()
        self.events=[]
        self.alarms_seen=[]
        self.transfers=[]
        self.leaders=[]
        self.elected={}
        self.probe_ids={}
        self.batch={}
        self.round_started={}
        self.round_finished={}
        self.last_witness={}
        for i,node in self.nodes.items():
            self.net.receivers[i]=lambda msg,n=node:self.receive(n,msg)
            node.start()
        self.clock.advance_to(650)
        self.observer=next(i for i in self.ids if self.nodes[i].role is Role.FOLLOWER)
        self.target=self.nodes[self.observer].leader_id
        self.reference=self.task()
        for _ in range(3):
            self.reference.run_round()
        self.net.elections.clear()
        self.base_bytes=self.net.bytes
        self.base_categories=self.net.categories.copy()
        self.record_start=len(self.net.records)
        self.net.election_times.clear()
        self.elected.clear()
        self.initial_leader=self.leader().node_id if self.leader() else None

    def task(self):
        return P2PFLTask(*make_non_iid_shards(num_peers=4,samples_per_peer=24,seed=stream_seed(self.seed,"workload")))

    def receive(self,node,msg):
        if msg.payload.get('study_kind')=='client':
            if node.role is Role.LEADER:
                session=self.sessions[node.node_id]
                # Clients can lag the committed prefix during a handover.
                session.sync()
                command=msg.payload['command']
                if command['round']<=session.book.round_id:
                    session.submit(command)
            return
        if msg.payload.get('study_kind')=='encoder':
            payload=base64.b64decode(msg.payload['data'])
            w=restore(payload,self.template) if self.mode=='original' else (unpack_exact if self.mode=='lossless' else unpack)(payload)
            self.model.set_encoder_weights(w)
            return
        if msg.term >= node.current_term and msg.msg_type in (MessageType.HEARTBEAT,MessageType.MODEL_SYNC):
            self.hearts[node.node_id,msg.sender_id]=(self.clock.now_ms,msg.boot_id)
        previous = (node.role, node.current_term)
        node.receive(msg)
        if node.role is Role.LEADER and previous != (node.role, node.current_term):
            if node.current_term in self.elected and self.elected[node.current_term][1] != node.node_id:
                raise AssertionError("election safety violation")
            self.elected[node.current_term] = (self.clock.now_ms,node.node_id)
        if msg.msg_type is MessageType.WITNESS_RESP:
            target = msg.payload.get('target')
            current = node.probes.replies.get(target, {})
            key = (node.node_id,msg.sender_id,target)
            if (msg.payload.get("probe_id") == self.probe_ids.get((node.node_id,target))
                    and msg.sender_id in current and key not in self.replies):
                self.replies[node.node_id,msg.sender_id,target] = (self.clock.now_ms,current[msg.sender_id])

    def probe_for(self,target):
        if target not in self.probes:
            probe=AlternateProbe(self.clock,self.seed+999+int(target),loss=.08)
            probe.adaptive=True
            self.probes[target]=probe
        return self.probes[target]

    def leader(self):
        candidates=[n for n in self.nodes.values() if n.role is Role.LEADER and n.node_id not in self.net.crashed]
        return max(candidates,key=lambda n:n.current_term,default=None)

    def fault(self,now,second=False):
        leader=self.leader()
        if leader is None:
            return False
        target=leader.node_id
        if self.case=='directional burst':
            for peer in self.ids:
                if peer!=target:
                    self.net.add_fault(FaultEvent(now,now+500,FaultType.ASYMMETRIC_LOSS,(target,peer),{'loss_ratio':.9}))
            return True
        if self.case=='partition recovery crash' and not second:
            for peer in self.ids:
                if peer!=target:
                    self.net.add_fault(FaultEvent(now, now+450,FaultType.LINK_DROP,(target,peer)))
            return True
        duration=500 if not second else 800
        end=now+duration
        self.events.append((target,now,end))
        self.net.add_fault(FaultEvent(now,end,FaultType.NODE_CRASH,(target,)))
        probe=self.probe_for(target)
        probe.net.add_fault(FaultEvent(now,end,FaultType.NODE_CRASH,('leader',)))
        return True

    def exchange_encoder(self,leader,now):
        if leader is None:return
        w=self.template
        data={'original':raw,'lossless':pack_exact,'int16':pack}[self.mode](w)
        self.net.send(Message(leader.node_id,self.observer,leader.current_term,MessageType.MODEL_SYNC,
                              payload={'study_kind':'encoder','data':base64.b64encode(data).decode()}))

    def evidence(self,now):
        node=self.nodes[self.observer]
        if node.leader_id is not None and node.leader_id!=node.node_id:
            self.target=node.leader_id
        target=self.target
        if target is None or target==self.observer:return
        seen,boot=self.hearts.get((self.observer,target),(-10000,None))
        fresh=now-seen<=80
        if not fresh and now-self.last_witness.get(target,-1000)>=100:
            node.query_witnesses(target)
            self.probe_ids[node.node_id,target] = node.probes.number
            self.replies = {k:v for k,v in self.replies.items() if (k[0],k[2]) != (node.node_id,target)}
            self.last_witness[target]=now
            self.probe_for(target).request(now)
        probe=self.probe_for(target)
        reports=[heard for (obs,peer,t),(at,heard) in self.replies.items()
                 if obs==self.observer and t==target and now-at<=120
                 and peer in node.probes.replies.get(target,{})]
        alive=sum(now-heard<=100 for heard in reports)
        confirmed=now-probe.confirmed<=50
        vector=self.alarms.setdefault(target,(Alarm(self.policy),TelemetryExtractor(heartbeat_interval_ms=40)))
        alarm,extractor=vector
        x=extractor.observe(target,now,received=fresh,witnesses_alive=alive,witnesses_queried=3)
        item=dict(time=now,received=fresh,replies=len(reports),alive=alive,confirmed=confirmed,
                  direct_boot=boot,alternate_boot=probe.boot_id)
        if alarm.step(self.model.predict_proba(x)[1],item):
            self.alarms_seen.append((target,now))
            key=(target,node.current_term)
            if key not in self.armed and node.role is Role.FOLLOWER and node.leader_id==target:
                self.armed.add(key)
                floor=SafeRaftPlanner(40,40,8,self.seed).safety_floor_ms
                node.schedule_follower_timeout(target,node.current_term,max(1.,floor-(now-seen)))

    def dispatch(self,now):
        node=self.nodes[self.observer]
        session=self.sessions[self.observer]
        session.sync()
        book=session.book
        rid=book.round_id
        if rid>3:return
        if rid not in self.batch:
            self.batch[rid]=[book.prepare(c) for c in book.task.clients if c not in book.accepted]
            self.round_started[rid]=now
        target=node.leader_id
        if target is None:return
        for i,cmd in enumerate(self.batch[rid]):
            if now-self.round_started[rid]>=i*125 and cmd['client'] not in book.accepted:
                self.net.send(Message('client-'+cmd['client'],target,node.current_term,MessageType.MODEL_SYNC,
                                      payload={'study_kind':'client','command':cmd}))

    def inspect(self,now):
        for n in self.nodes.values():
            if n.node_id not in self.net.crashed:
                s=self.sessions[n.node_id]
                s.sync()
                for rid in range(1,s.book.round_id):
                    if rid not in self.round_finished:
                        self.round_finished[rid]=now
        committed={}
        for n in self.nodes.values():
            for i,entry in enumerate(n.log[:n.commit_index+1]):
                if i in committed:
                    assert committed[i]==entry, 'committed prefix mismatch'
                committed[i]=entry
        leader=self.leader()
        if leader and (not self.leaders or self.leaders[-1][1:]!=(leader.current_term,leader.node_id)):
            self.leaders.append((now,leader.current_term,leader.node_id))
        return leader

    def run(self):
        first=second=False
        for now in range(675,4201,25):
            self.clock.advance_to(now)
            leader=self.inspect(now)
            if now>=900 and not first:first=self.fault(now)
            if now>=1500 and not second:second=self.fault(now,True)
            if now%50==0 and self.observer not in self.net.crashed:self.evidence(now)
            if now>=750 and now%50==0 and self.observer not in self.net.crashed:self.dispatch(now)
            if now in (750,1250,1750,2250,2750):self.exchange_encoder(leader,now)
        return self.result()

    def result(self):
        from src.fl.update_receipts import model_version
        episodes = []
        for target,a,b in sorted(self.events):
            if episodes and episodes[-1][0] == target and episodes[-1][2] >= a:
                episodes[-1] = (target,episodes[-1][1],max(b,episodes[-1][2]))
            else:
                episodes.append((target,a,b))
        episodes.sort(key=lambda entry: entry[1])
        hits=[next((t-a for n,t in self.alarms_seen if n==target and a<=t<b),None)
              for target,a,b in episodes]
        final=max((s.book for s in self.sessions.values()),key=lambda b:b.round_id)
        completed=final.round_id-1
        exact=completed==3 and final.version==model_version(self.reference.parameters)
        assert completed<=3 and final.applied_count<=12
        elected = sorted((time,term,leader) for term,(time,leader) in self.elected.items())
        failovers=[next((t-a for t,term,n in elected if n!=target and a<=t<b),None)
                   for target,a,b in episodes]
        false_ticks=[(n,t) for n,t in self.alarms_seen
                     if not any(n==x and a<=t<b for x,a,b in self.events)]
        false_episodes=sum(i==0 or n!=false_ticks[i-1][0] or t-false_ticks[i-1][1]>50
                           for i,(n,t) in enumerate(false_ticks))
        alternate=sum(len(p.net.records) for p in self.probes.values())
        return dict(seed=self.seed,case=self.case,policy=self.policy,mode=self.mode,
                    schedule="dynamic_current_leader",
                    injected_faults=[dict(start=f.start_time,end=f.end_time,kind=f.fault_type.name,
                                          targets=f.target_nodes,params=f.params) for f in self.net.faults],
                    network=self.net.accounting(self.record_start),
                    fault_events=self.events,crash_episodes=episodes,leader_events=elected,
                    initial_leader=self.initial_leader,crashes=len(hits),
                    hits=sum(h is not None for h in hits),delays=[h for h in hits if h is not None],
                    attempts=len(self.net.elections),leaders=len(elected),
                    election_events=[(t,term,node) for (node,term),t in self.net.election_times.items()],
                    failovers=sum(t is not None for t in failovers),failover_delays=[t for t in failovers if t is not None],
                    false_episodes=false_episodes,
                    false_alarms=sum(not any(n==x and a<=t<b for x,a,b in self.events) for n,t in self.alarms_seen),
                    completed=completed,exact=exact,accuracy=final.task.test_accuracy(),
                    reference_accuracy=self.reference.test_accuracy(),round_finished=self.round_finished,
                    traffic_bytes=self.net.bytes-self.base_bytes,encoder_bytes=self.net.categories.get('encoder',0)-self.base_categories.get('encoder',0),
                    alternate_attempts=alternate,applied=final.applied_count,
                    alternate_network=[p.net.accounting() for p in self.probes.values()])


def run():
    assert flower_runtime_status()['backend']=='flower'
    rows=[]
    for seed in range(380100,380120):
        for case in CASES:
            for policy in POLICIES:
                rows.append(Trial(seed,case,policy,'original').run())
            for mode in ('lossless','int16'):
                rows.append(Trial(seed,case,'adaptive',mode).run())
    save('raft_fl_independent.json',rows)
    for policy in POLICIES:
        g=[r for r in rows if r['policy']==policy and r['mode']=='original']
        print(policy,[sum(r[k] for r in g) for k in ('hits','crashes','attempts','leaders','false_alarms','completed','exact')],float(np.mean([r['accuracy'] for r in g])),flush=True)
    for mode in ('original','lossless','int16'):
        g=[r for r in rows if r['policy']=='adaptive' and r['mode']==mode]
        print(mode,[np.mean([r[k] for r in g]) for k in ('traffic_bytes','encoder_bytes','accuracy')],sum(r['hits'] for r in g),flush=True)

if __name__=='__main__':
    run()
