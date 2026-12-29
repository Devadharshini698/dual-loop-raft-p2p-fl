import { memo, useEffect, useRef, useState } from 'react'
import { ChevronLeft, ChevronRight, Pause, Play, RotateCcw, SkipForward, TriangleAlert } from 'lucide-react'
import { fmt, cases, code, move } from './formal'
import { Evidence, Scope, Select, Tabs, Verdict, CopyText } from './Archive'
import { Leadership } from './Explorer'

const insights={
  'MR3-N2':'A timeout can occur before a contribution is successfully committed.',
  'MR4-N2':'Successful delivery alone cannot establish successful model publication.',
  C3:'The collector received the forwarded payload. The original client exited before returning its Flower control response. The retry reused the same identity and payload.',
  C9:'Round 2 already had authorization. The replacement restored the staged tensors, reconstructed the aggregate and published round 2 once.',
  C10:'Round 2 was already durable. Startup recomputed its aggregate to validate the checkpoint. The first new publication was round 3.',
  C12:'Authorization survived the leader exit. Publication could proceed before the replacement election.',
  D10:'A round 1 payload failed the round 2 context check. The later round 5 recommitment produced one logical checkpoint.',
  C4:'The relay exited before forwarding. Four eligible contributions could not authorize a five-client round. The previous checkpoint survived.',
}
const seconds=n=>n.toFixed(3)+' s'

function Views({trace}){
  return <div className="views">
    <p>Round 10 · Leadership observations from clients, not election votes</p>
    <div>{trace.views.map(([id,term,leader])=><div key={id} className={term===trace.highest?'latest':''}>
      <b>Node {id.slice(4)}</b><span>Term {term}</span><span>Leader {leader.slice(4)}</span></div>)}</div>
    <p>Term {trace.highest} · {trace.agreement} agreeing reports, 3 required.</p>
  </div>
}

function Finding({t,trace}){
  const c=code(t)
  return <div className="trace-finding">
    <h4>{insights[c]}</h4>
    {c==='MR3-N2'&&<>
      <p>Round 2 · Client 1 timed out before the collector received its payload. The server later confirmed authorization, persisted the model and supplied a matching receipt.</p>
      <p>Refusal to persistence · <b>{fmt(trace.monotonic)} ms</b> on the monotonic clock. The timeline uses separately recorded UTC timestamps.</p>
    </>}
    {trace.views&&<><p>All five direct updates arrived. Earlier refusals in rounds {trace.prior.join(', ')} were recovered through the relay.</p><p>Selection failed in the highest term. No new checkpoint was published. The cause of the leadership change remains unknown.</p></>}
    {trace.times&&<p>Durable progression <b>{trace.progression.replaceAll('->',' → ')}</b> · Runner resubmission · Seed {t.seed}<br/>
      Exit to confirmation <b>{seconds(trace.times[0])}</b><br/>Exit to checkpoint <b>{seconds(trace.times[1])}</b><br/>
      Post-restore to confirmation <b>{seconds(trace.times[2])}</b></p>}
    {c==='C12'&&<p>Round 2 appears at two physical log positions. They represent one durable application of the same membership.</p>}
    <p className={t.full?'ok':'warn'}>Final · {t.completed}/{t.target} rounds · {t.acknowledged} reconciled · {t.pending} pending</p>
  </div>
}

function Timeline({t,trace}){
  const [index,seek]=useState(0)
  const [playing,play]=useState(false)
  const [interval,speed]=useState('1500')
  const list=useRef(null)
  const events=trace.events, e=events[index], last=index===events.length-1
  function jump(i){play(false);seek(i)}
  function step(action){jump(move(trace,index,action))}
  useEffect(()=>{
    if(!playing || last){play(false);return}
    const timer=setTimeout(()=>seek(move(trace,index,'next')),Number(interval))
    return ()=>clearTimeout(timer)
  },[index,playing,interval,last,trace])
  useEffect(()=>{
    const parent=list.current, active=parent.children[index]
    if(active.offsetTop<parent.scrollTop || active.offsetTop+active.offsetHeight>parent.scrollTop+parent.clientHeight)
      parent.scrollTop=active.offsetTop-parent.clientHeight/2
  },[index])
  return <section className="surface timeline-panel">
    <div className="archive-row">
      <h3>{t.id} <span>{cases[code(t)]}</span></h3><small>Seed {t.seed} · {t.mode} · {t.completed}/{t.target} rounds</small>
    </div>
    <div className="timeline-grid">
      <section>
        <div className="trace-clock">Rounded {trace.clock} offsets · ms from {trace.baseline}</div>
        <div className="trace-list" ref={list}>{events.map((r,i)=>
          <button key={i} aria-current={index===i?'step':undefined} onClick={()=>jump(i)}
            className={(i===trace.failure?'fault ':'')+(index>i?'past':'')}>
            <time>{fmt(r.ms)}</time><i/><span>{r.label}</span><small>R{r.logical}</small>
          </button>)}</div>
        {trace.views&&<Views trace={trace}/>}
      </section>
      <section>
        <div className="current-event" aria-live="polite">
          <div>Event {index+1} / {events.length} · Round {e.logical} · {fmt(e.ms)} ms</div>
          <strong>{e.label}</strong>
          <small>{e.source} · {e.code}</small>
          {e.utc&&<small>{e.utc.slice(0,26).replace('T',' ')} UTC</small>}
        </div>
        <Finding trace={trace} t={t}/>
      </section>
    </div>
    <div className="replay-tools">
      <button aria-label="Restart" title="Restart" onClick={()=>step('first')}><RotateCcw size={16}/></button>
      <button disabled={!index} onClick={()=>step('back')}><ChevronLeft size={15}/>Previous</button>
      <button className="play-trace" data-playback="" onClick={()=>{if(last)seek(0);play(!playing)}}>{playing?<Pause size={15}/>:<Play size={15}/>}{playing?'Pause':'Replay'}</button>
      <button disabled={last} onClick={()=>step('next')}>Next<ChevronRight size={15}/></button>
      <button onClick={()=>step('fault')}><TriangleAlert size={15}/>Jump to failure</button>
      <button onClick={()=>step('end')}><SkipForward size={15}/>Final outcome</button>
      <label>Compressed <select aria-label="Replay pace" value={interval} onChange={e=>speed(e.target.value)}>
        {['750','1500','3000'].map(n=><option key={n} value={n}>{Number(n)/1000} s/event</option>)}</select></label>
    </div>
    <Verdict trial={t}/>
    <details className="trace-notes"><summary>How to read this trace</summary>
      <p>Selected recorded events from one execution. Replay advances at fixed presentation intervals. Offsets show measured time with negative values before the origin. Equal rounded offsets do not establish sub-millisecond ordering. The final assessment summarizes the whole run.</p>
      {trace.contribution&&<><p>From direct refusal to membership selection, subtracting full UTC timestamps gives 6,673.469 ms, displayed as 6,673 ms. Appendix K rounds each timestamp first, yielding 6,674 ms. The separate monotonic interval to checkpoint publication is 6,937 ms.</p>
        <CopyText value={trace.contribution} label="contribution identity"/></>}
      {trace.times&&<p>Exit means an observed worker termination. Post-restore begins at RECOVERY_STARTED after loading and validation. Server confirmation means RECOVERY_COMPLETED, distinct from CHECKPOINT_PERSISTED. These intervals do not measure elections.</p>}
      <p>Sources · data/events.json.gz, data/proofs.json and FINAL_RESULTS.json. Receipt totals refer to the complete run.</p>
    </details>
  </section>
}

function Compare({data,traces}){
  const [a,b]=['M/MR3-N2','M/MR4-N2'].map(id=>data.trials.find(t=>t.id===id))
  const rows=[
    ['Transport','Client 1 timed out waiting for a reply','All five direct paths delivered'],
    ['Arrival','The relay forwarded the same contribution','All five round 10 payloads arrived'],
    ['Membership','Five clients selected','Only two reports agreed in the highest term'],
    ['Authorization','Server confirmed the manifest','Selection failed before authorization'],
    ['Publication','Round 2 persisted once','Round 10 blocked, round 9 retained'],
    ['Receipts · whole run',... [a,b].map(t=>t.acknowledged+' reconciled · '+t.pending+' pending')],
    ['Training',...[a,b].map(t=>t.completed+' / '+t.target+' rounds')],
  ]
  return <section className="surface fact-sheet"><h3>Did the contribution change the model?</h3>
    <p>A transport result cannot establish the durable effect of an update.</p>
    <div className="archive-scroll"><table className="contrast"><thead><tr><th>Seed 42</th><th>MR3-N2 · Round 2</th><th>MR4-N2 · Round 10</th></tr></thead>
      <tbody>{rows.map(([label,x,y])=><tr key={label}><td>{label}</td><td>{x}</td><td>{y}</td></tr>)}</tbody>
    </table></div>
    <p>Both original verifications failed. Review supported MR3 completion and MR4 unexpected safe noncompletion. The MR4 application stopped before publication. This does not show a Raft safety failure.</p>
    <Views trace={traces.cases[b.id]}/>
  </section>
}

function Process({data,traces,seed}){
  const groups=['C3','C9','C10']
  const lookup=g=>data.trials.find(t=>code(t)===g && t.seed===Number(seed))
  return <section className="surface fact-sheet">
    <h3>What survived the interrupted job?</h3>
    <p>Explicit runner resubmission · 5 trials per intervention. Progress counts durable rounds before and after resubmission.</p>
    <div className="archive-scroll"><table className="process-table"><thead><tr><th>Intervention</th><th>Progression</th><th>What happened on restart</th></tr></thead>
      <tbody>{groups.map(g=><tr key={g}><td>{g} · {cases[g]}</td><td>{traces.cases[lookup(g).id].progression.replaceAll('->',' → ')}</td><td>{insights[g]}</td></tr>)}</tbody>
    </table></div>
    <h4>Time to the first new durable round</h4>
    <div className="archive-scroll"><table><thead><tr><th>Comparison</th><th>Exit → server confirmation</th><th>Exit → persistence</th><th>Post-restore → confirmation</th></tr></thead>
      <tbody>{['Selected seed','Group median'].flatMap((type,i)=>(i?[...groups,'all']:groups).map(g=>{
        const v=i?traces.medians[g]:traces.cases[lookup(g).id].times
        return <tr key={type+g} className={i?'average-row':''}><td>{g==='all'?'Overall':g} · {i?'median, n='+ (g==='all'?15:5):'seed '+seed}</td>
          {v.map((n,j)=><td key={j}>{seconds(n)}</td>)}</tr>
      }))}</tbody>
    </table></div>
    <p>Exit starts when the worker termination was observed. Persistence marks CHECKPOINT_PERSISTED. Server confirmation marks RECOVERY_COMPLETED. Post-restore starts at RECOVERY_STARTED, excluding checkpoint loading and validation. It measures only the remaining interval. None of these clocks measures election latency.</p>
    <small>Monotonic differences · data/proofs.json and events.json.gz · Overall medians use all 15 individual observations.</small>
  </section>
}

function Cases({data,traces,initial}){
  const [tab,set]=useState('Event replay')
  const [which,choose]=useState(initial||'MR3-N2')
  const [seed,select]=useState('42')
  const group=data.trials.filter(t=>code(t)===which)
  const t=group.length===1?group[0]:group.find(t=>String(t.seed)===seed)
  return <div className="archive">
    <div className="archive-row">
      <Tabs value={tab} set={set} items={['Event replay','MR3 vs MR4','Process recovery','Leadership']}/>
      {(tab==='Process recovery'||(tab==='Event replay'&&group.length>1))&&
        <Select name="Seed" items={data.trials.filter(t=>code(t)==='C9').map(t=>t.seed)} value={seed} set={select}/>}
    </div>
    {tab==='Event replay'&&<>
      <div className="case-picker">{Object.keys(cases).map(k=>
        <button key={k} title={cases[k]} onClick={()=>choose(k)} aria-pressed={which===k}>{k}</button>)}</div>
      <Timeline key={t.id} t={t} trace={traces.cases[t.id]}/>
    </>}
    {tab==='MR3 vs MR4'&&<Compare data={data} traces={traces}/>}
    {tab==='Process recovery'&&<Process data={data} traces={traces} seed={seed}/>}
    {tab==='Leadership'&&<Leadership data={data}/>}
    <Scope data={{...data,sources:[...new Set([...data.sources,...traces.sources])]}}/>
  </div>
}

export default memo(function Replay({cue}){
  return <Evidence path="records">{data=><Evidence path="traces">{traces=>
    <Cases key={cue?.id} initial={cue?.page==='failures'?cue.preset:null} data={data} traces={traces}/>}</Evidence>}</Evidence>
})
