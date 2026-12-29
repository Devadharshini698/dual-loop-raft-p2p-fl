const electionSteps=[[0,'Stable'],[4,'Offline'],[5,'Missed beats'],[6,'RequestVote'],[7,'Majority'],[8,'Heartbeats'],[13,'Rejoined']]
const witnessSteps=[[0,'Stable'],[4,'Probe'],[6,'Campaign'],[8,'Reply'],[10,'Local terms'],[11,'Step-down'],[12,'Majority'],[14,'Restored']]

export function note(s,enhanced) {
  const t=s.tick
  if(s.scenario==='leader'){
    if(t<4)return 'Node 1 sends heartbeats in term 7. Five voters require three votes.'
    if(t===4)return 'Node 1 is offline. The failed paths mark missing heartbeats.'
    if(t===5)return 'No leader heartbeat. Node 2 waits for its election timeout.'
    if(t===6)return 'Timeout expires. Node 2 enters T8, votes for itself and sends RequestVote.'
    if(t===7)return 'Nodes 3 and 4 grant votes. Node 2 wins with 3 of 5. Node 1 restarts at T7.'
    if(t<13)return enhanced?'Node 2 sends T8 heartbeats. Cyan arrows show a separate FL handover.':'Node 2 sends T8 heartbeats while Node 1 restarts with boot ID 5.'
    return 'Node 1 accepts T8 and follows Node 2. A reboot gives no leadership rights.'
  }
  if(s.scenario==='ambiguous' && t>=4){
    if(!enhanced){
      if(t<6)return 'Node 3 misses the leader’s directed heartbeat. Its local term is still 7.'
      if(t<=10)return 'Node 3 votes for itself in T8. Node 1 still leads locally in T7 pending message delivery.'
      if(t===11)return 'Node 1 receives RequestVote for T8, updates its term and steps down.'
      if(t===12)return 'Nodes 2 and 4 grant votes. With its own vote, Node 3 wins term 8.'
      return 'Node 3 leads in T8. All followers have received the higher term.'
    }
    if(t<8)return 'Node 1 suspects a gap and asks Node 4 for its last observation of Node 3.'
    if(t<14)return 'Node 4 reports recent contact with Node 3, boot 3. Node 1 receives the reply.'
    return 'The direct path is restored. The earlier report gives no continuing health guarantee.'
  }
  if(s.scenario==='isolation'&&t>=3&&t<21)return 'The observer cannot reach any witnesses. No vote or majority can be inferred.'
  if(s.scenario==='isolation'&&t>=21)return t<43?'Links restored. The earlier gap still lacks evidence.':'Unresolved at the horizon. Excluded from training.'
  if(s.scenario==='drift'&&t>=5&&t<50)return 'Regime B · Variable latency and loss on the path to Node 3.'
  return 'Heartbeat routes from the active leader to its followers.'
}

export function Milestones({mission}){
  const {state:s,control,connected}=mission
  const crash=s.scenario==='leader'
  if(!crash&&s.scenario!=='ambiguous')return null
  const steps=crash?electionSteps:witnessSteps
  const tick=s.tick, ballot=s.election
  const current=steps.filter(([n])=>n<=tick).at(-1)[0]
  function seek(n){
    if(n<tick)control('reset')
    if(n===tick)control('pause')
    else if(n>0)control('step',n<tick?n:n-tick)
  }
  return <div className="milestones">
    <nav aria-label="Scripted milestones">{steps.map(([n,title])=>
      <button key={n} disabled={!connected} aria-current={current===n?'step':undefined}
        onClick={()=>seek(n)} title={'Pause at tick '+n}><span>{n}</span>{title}</button>)}</nav>
    {crash?<p><b>{ballot?`T8 · Node 2 ${ballot.won?'elected':'campaigning'}`:'Five voters'}</b>
      {ballot?` · Votes ${ballot.votes.length}/5 · Required ${ballot.required} · ${ballot.won?'Self + Nodes 3 and 4':'Self only'}`:' · Majority 3 · Same rules on both sides'}</p>:
      <p><b>Node 1 · Advisory</b> {tick<4?'Waiting for a gap':tick<8?'Awaiting Node 4':tick<14?
        `${s.dual_loop.planner_and_fl.recommended_timeout_ms} ms timeout · No handover`:'Direct route available'}</p>}
  </div>
}

export function EvidenceNote({scenario}){
  if(scenario==='ambiguous')return <details className="archive-scope">
    <summary>Witness evidence · A local observation cannot cast votes or create a quorum</summary>
    <p>In the scripted advisory view, Node 1 flags a gap on the 1 → 3 path. Node 4 supplies a positive last-heard report about Node 3 with the same boot ID. The illustration supplies that observation directly. It does not show a new probe from 4 to 3 or a measured receipt. The research protocol checks the request, term, boot and freshness.</p>
    <p>Only Node 1’s bounded advice changes. A reply cannot authorize a checkpoint, prove permanent health or defer elections indefinitely. It does not reset Node 3’s timer. The two views illustrate possible timelines, not measured effects of the witness.</p>
    <p>In the standard example Node 3 times out at tick 6. The request to Node 1 is shown on arrival at tick 11. Eligible peers 2 and 4 grant votes at tick 12. Local terms advance on receipt.</p>
  </details>
  if(scenario==='leader')return <details className="archive-scope">
    <summary>Election details · Scripted messages, same majority in both views</summary>
    <p>Both views use the same eligible voters and assume an up-to-date candidate log. Only reachable requests and the first two peer grants are highlighted. The grant frame precedes the first heartbeat frame. Boot 5 starts at tick 7 and the former leader rejoins at tick 13. No rejected vote is scripted.</p>
  </details>
  return null
}
