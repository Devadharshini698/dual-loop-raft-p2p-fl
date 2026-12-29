import { Activity, Pause, Play, RotateCcw, ShieldAlert, Skull, Waves, CheckCircle2 } from 'lucide-react'
import Topology from './Topology'

const scenarios = [
  ['ambiguous', ShieldAlert, 'Asymmetric link failure'],
  ['leader', Skull, 'Leader crash and reboot'],
  ['drift', Waves, 'Network concept drift'],
  ['isolation', Activity, 'Local observer isolation'],
]

import { Milestones, EvidenceNote, note } from './Election'

function NetworkView({state:s, enhanced}) {
  const voters=s.election
  const overlay=voters?.arrows.length && (!enhanced||voters.both)
  const links=overlay?voters.arrows:enhanced?s.links:s.standard_links
  const nodes=enhanced?s.nodes:s.standard_nodes
  const leader=nodes.find(n=>n.role==='leader')
  const kinds = [...new Set(links.map(l => l.kind))]
  const key = {heartbeat:'Heartbeat path',drop:'Unavailable',witness:'Witness request',reply:'Witness reply',fl:'FL transfer',request:'RequestVote',grant:'Vote granted'}
  return <article className="topology-frame">
    <div className={'topology-label '+(enhanced ? 'dual' : '')}>{enhanced ? 'Dual-loop Raft' : 'Standard Raft'}
      <span>{leader?'Leader '+leader.label.slice(-1)+' · T'+leader.term:'No leader'} · Highest T{Math.max(...nodes.map(n=>n.term))}</span></div>
    <div className="topology-shell"><Topology nodes={nodes} links={links}/></div>
    <div className="graph-key">{kinds.map(k => <span key={k}><i className={'path-'+k}/>{key[k]}</span>)}</div>
    <p className="network-story">{note(s,enhanced)}</p>
  </article>
}

export default function ControlPanel({ mission, check }) {
  const {state:s, control, chooseScenario, connected} = mission
  return <div className="live-area">
    <div className="scenario-selector">
      {scenarios.map(([id,Icon,title])=><button key={id} aria-pressed={s.scenario===id}
        onClick={()=>chooseScenario(id)}><Icon size={17}/>{title}</button>)}
    </div>
    <div className="console-tools">
      <button className="main-action" data-playback="" onClick={()=>control(s.playing?'pause':'play',s.speed)}>
        {s.playing?<Pause size={15}/>:<Play size={15}/>}{s.playing?'Pause':s.tick>=64?'Replay':'Play'}</button>
      <button onClick={()=>control('step',1)}>+1 tick</button>
      <button onClick={()=>control('step',10)}>+10 ticks</button>
      <button onClick={()=>control('reset')}><RotateCcw size={15}/>Reset</button>
      <select value={s.speed} aria-label="Playback speed" onChange={e=>control('speed',Number(e.target.value))}>
        {[.5,1,2,4].map(speed=><option value={speed} key={speed}>{speed}×</option>)}
      </select>
      <span>Tick <b>{s.tick}</b></span><span>Virtual <b>{s.virtual_ms.toLocaleString()} ms</b></span>
      <span>Highest observed term <b>{Math.max(...s.standard_nodes.concat(s.nodes).map(n=>n.term))}</b></span>
    </div>
    <Milestones mission={mission}/>
    <div className="dual-views"><NetworkView state={s}/><NetworkView state={s} enhanced/></div>
    <div className="sim-foot">
      <div className="graph-key">{['Leader','Follower','Candidate','Suspected','Offline','Rejoining'].map((label,i)=>
        <span key={i}><i className={'key-'+label}/>{label}</span>)}</div>
      <span>{!connected && 'Last frame · '}Scripted events · 50 virtual ms per tick · Seed {s.seed}</span>
      <button onClick={check}><CheckCircle2 size={16}/>Run all checks</button>
    </div>
    <EvidenceNote scenario={s.scenario}/>
  </div>
}
