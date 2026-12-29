import { memo, useEffect, useState } from 'react'
import { ArrowLeft, ArrowRight, CircleCheck, Fingerprint, Pause, Play, RotateCcw, Sigma, ShieldAlert } from 'lucide-react'
import ProtocolMap from './ProtocolMap'
import { frame, modes, stages, limit } from './lifecycle'

function ArchivedIdentity() {
  const [data,setData]=useState(null)
  const [full,setFull]=useState(false)
  const load=async () => {
    try {
      const res=await fetch('/api/identity-example')
      const value=await res.json()
      setData(res.ok ? value : {error:value.detail})
    } catch { setData({error:'Recorded identity unavailable · data/prefix.json.gz'}) }
  }
  if (!data) return <button onClick={load}>Inspect a recorded identity</button>
  if (data.error) return <p role="alert">{data.error}</p>
  return <div className="archive-id">
    <h4>Recorded example · {data.run} · Separate from illustration</h4>
    <p>Session {data.session} · Round {data.round} · {data.client} · {data.samples} samples</p>
    {['base','contribution_id','digest'].map((k,i)=><p key={k}>{['Starting model','Contribution','Payload'][i]} <code>{full?data[k]:data[k].slice(0,14)+'…'}</code></p>)}
    <button onClick={()=>setFull(!full)}>{full?'Shorten':'Expand'} digests</button>
  </div>
}

function Inspector({f}) {
  const fields=[['Session','Example A'],['Logical round','3'],['Client','C1'],['Samples','90'],
    ['Starting model','H(W₂)'],['Contribution ID',f.identity||'Not assigned'],['Payload digest',f.identity?'d₁':'Not assigned'],
    ['Route',f.route],['Journal',f.journal],['Membership',f.membership],['Checkpoint',f.checkpoint]]
  return <details className="learning-note">
    <summary><Fingerprint size={18}/>Contribution identity inspector</summary>
    <p>Illustrative values · Client 1. Symbols stand for digests.</p>
    <dl>{fields.map(([label,value])=><div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
    <code>k = H(session, round, base_model_digest, client_id)</code>
    <p>The separate payload digest binds the sample count to the tensor digest. Changing route changes neither key nor content. A conflicting copy must be rejected.</p>
    <ArchivedIdentity/>
  </details>
}

function FedAvg() {
  const xs=[0.5,0.7,0.6,0.8,0.9]
  const average = a => a.reduce((s,x)=>s+90*x,0)/(90*a.length)
  return <details className="learning-note">
    <summary><Sigma size={18}/>How FedAvg weights the updates</summary>
    <p>Five required clients × 90 samples = 450 samples. Each client contributes 20%.</p>
    <div className="equation">W<sub>r</sub> = Σᵢ (nᵢ × Uᵢ) / Σᵢ nᵢ</div>
    <p>Uᵢ is client i’s tensor update and nᵢ is its sample count. The server adds weighted tensors in ascending client order using binary64, then divides once.</p>
    <h4>Educational scalar example · {xs.join(', ')}</h4>
    <p>Correct mean <b>{average(xs).toFixed(2)}</b> · Missing C5 <b>{average(xs.slice(0,4)).toFixed(2)}</b> · Counting C5 twice <b>≈ {average([...xs,xs[4]]).toFixed(4)}</b></p>
    <p>The last two illustrate errors. The protocol excludes partial sets and extra duplicate weight.</p>
  </details>
}

function Stepper({f,go}) {
  return <nav className="steps" aria-label="Contribution lifecycle">
    {stages.map(([name,short],i)=><button key={name} title={name} aria-label={name} disabled={i>=f.end}
      aria-current={i+1===f.stage?'step':undefined} className={i+1<f.stage?'complete':''} onClick={()=>go(i+1)}>
      <i>{i+1<f.stage?'✓':i+1}</i>{short}</button>)}
  </nav>
}

function Statistics({f}) {
  const rows=[['Payload arrivals',f.arrivals.length],['Unique eligible',f.stage<4?'—':f.unique.length],
    ['Authorized members',f.authorized.length],['New checkpoints',Number(f.published)],['C1 journal',f.journal]]
  return <dl className="cycle-totals">{rows.map(([label,val])=><div key={label}><dt>{label}</dt><dd>{val}</dd></div>)}</dl>
}

function Guide({f,go,playing,toggle}) {
  const last=f.stage===f.end
  const warning=f.stopped || (f.mode==='stop' && f.stage===3)
  return <div className="walk-guide">
    <div className="stage-no">Stage {f.stage} of {stages.length}</div>
    <h3>{f.title}</h3>
    <span className={'step-status'+(warning?' stopped':'')}>{warning?<ShieldAlert size={15}/>:<CircleCheck size={15}/>}{f.flag}</span>
    <p aria-live="polite">{f.text}</p>
    <details key={f.mode+f.stage} onToggle={e=>{if(e.currentTarget.open && playing) toggle()}}>
      <summary>Technical detail</summary><p>{f.detail}</p>
    </details>
    <div className="walk-buttons">
      <button title="Restart walkthrough" aria-label="Restart walkthrough" onClick={()=>go(1)}><RotateCcw size={16}/></button>
      <button aria-label="Previous stage" title="Previous" disabled={f.stage===1} onClick={()=>go(f.stage-1)}><ArrowLeft size={16}/></button>
      <button className="main-action" data-playback="" onClick={toggle}>{playing?<Pause size={14}/>:<Play size={14}/>}{playing?'Pause':last?'Replay':'Play'}</button>
      <button disabled={last} onClick={()=>go(f.stage+1)}>Next<ArrowRight size={15}/></button>
    </div>
  </div>
}

export default memo(function Walkthrough({active,cue}) {
  const [mode,setMode]=useState('normal')
  const [stage,setStage]=useState(1)
  const [playing,setPlaying]=useState(false)
  useEffect(()=>{
    if(cue?.page==='recovery'){setPlaying(false);setStage(cue.stage);setMode(cue.preset)}
  },[cue])
  const f=frame(mode,stage)
  const go=i=>{setPlaying(false);setStage(i)}
  const toggle=()=>{if(stage===f.end)setStage(1);setPlaying(!playing)}
  useEffect(()=>{
    if (!active || stage===f.end) {setPlaying(false);return}
    if (!playing) return
    const timer=setTimeout(()=>setStage(stage+1),10000)
    return ()=>clearTimeout(timer)
  },[active,stage,playing,f.end])
  if (!active) return null
  return <section className="walkthrough" aria-label="Illustrative protocol walkthrough">
    <div className="route-options">{Object.entries(modes).map(([id,name],i)=>
      <button key={id} aria-pressed={mode===id} onClick={()=>{setMode(id);go(Math.min(stage,limit(id)))}}>
        <span>{'ABCD'[i]}</span>{name}</button>)}</div>
    <Stepper f={f} go={go}/>
    <div className="surface walk-card">
      <div className="walk-split"><ProtocolMap f={f}/><Guide f={f} go={go} playing={playing} toggle={toggle}/></div>
      <Statistics f={f}/>
    </div>
    <details className="protocol-detail" onToggle={e=>{if(e.currentTarget.open)setPlaying(false)}}>
      <summary>Protocols and storage <span>TCP · gRPC · UDP · Local · SQLite</span></summary>
      <div>
        <p><b>Application TCP</b> · N1 sends directly. N2 first tries direct delivery, then permits one relay attempt per fit call on transport failure. A four-byte length prefixes the frame. Both paths preserve identity, sample count and content.</p>
        <p><b>Flower gRPC</b> · N0 returns parameters through Flower. In N1 and N2 the client returns control metadata through Flower and separately delivers its contribution tensors to the collector over TCP.</p>
        <p><b>Local inbox → Raft</b> · The ServerApp submits a manifest file and checks committed state. Voters use UDP for heartbeats, elections and log replication. Raft authorizes membership. Full model tensors stay outside the consensus log.</p>
        <p><b>Local staging → SQLite</b> · The staged manifest and tensors support recovery. Publication atomically writes the model checkpoint and completed-round membership. Staging alone cannot establish publication.</p>
        <p><b>Client journals</b> · Pending identities and payload information survive locally. Clients later check receipts against their retained submissions. This is separate from the server’s checkpoint transaction.</p>
        <p><b>Deployment scope</b> · Multiple processes on one trusted Windows host with surviving storage. The diagram illustrates adapter delivery. A transport reply alone cannot establish inclusion.</p>
      </div>
    </details>
    <div className="explainers"><Inspector f={f}/><FedAvg/></div>
  </section>
})
