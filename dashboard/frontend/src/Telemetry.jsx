import { memo, useEffect, useState } from 'react'
import { Evidence } from './Archive'

export const signals=[
  ['Heartbeat mean','Mean gap between received heartbeats ÷ 200 ms.'],
  ['Heartbeat variation','Standard deviation of received gaps ÷ 100 ms.'],
  ['Mean round-trip time','The demo uses simulated one-way delivery delay as an RTT proxy ÷ 100 ms.'],
  ['Jitter','Standard deviation of delivery delays ÷ 100 ms.'],
  ['Packet loss','Share of missing deliveries in the current window.'],
  ['Consecutive misses','Current missed heartbeat run ÷ 20.'],
  ['Term change','Demo indicator for a term above 7, divided by 5.'],
  ['Log lag','Simulated lag ÷ 20 entries. A missing delivery supplies four entries.'],
  ['Witness availability','Positive replies ÷ queries for this observation. Only the tick 8 witness reply supplies this feature in the asymmetric preset.'],
  ['Local health lag','Scripted delay at the observing peer ÷ 100 ms.'],
]
export function Signals({state}){
  const [focus,set]=useState(0)
  return <div>
    <p className="section-label">Ten inputs · Up to 20 events</p>
    <div className="signal-list">{state.features.map(({value,name},i)=>
      <button key={name} className="feature-row" aria-pressed={focus===i} onClick={()=>set(i)} onFocus={()=>set(i)}>
        <span className="feature-index">{String(i+1).padStart(2,'0')}</span>
        <span>{signals[i][0]}</span>
        <span className="feature-track"><i style={{width:(state.feature_available[i]?value:0)*100+'%'}}/></span>
        <span className="font-mono">{state.feature_available[i]?value.toFixed(3):'—'}</span>
      </button>)}</div>
    <p className="reading" aria-live="polite"><b>{signals[focus][0]}</b> · {signals[focus][1]}</p>
    <p className="reading">Select an input for its scale. Values are clipped to [0, 1]. A dash marks insufficient observations or no report. The demo vector uses zero for missing values.</p>
  </div>
}

export function Loops({state,choose}){
  return <div className="loop-grid">
    <section><h3>Fast loop</h3>Each peer predicts locally. Later protocol evidence can supply labels for local updates. The demo trains on scripted examples and labels.</section>
    <section><h3>Slow loop</h3>Peers aggregate shared encoder weights while each keeps its classification head. The displayed version is part of the scenario.</section>
    <section><h3>Concept drift</h3>Changing delay or loss can make earlier patterns unreliable. At tick 5 the drift preset changes the examples and local lag.
      <button onClick={()=>choose('drift')}>Load drift paused</button></section>
    <section><h3>Raft safety gate</h3>Advice can adjust permitted timeouts or provisional buffering. It cannot override votes, majorities, log commitment or checkpoint authority.</section>
    <p>Demo detector · {state.tick===0?'Awaiting observations':state.dual_loop.fast_loop.drift_detected?'Drift detected':'No current drift signal'} · Scores describe this simulation only.</p>
  </div>
}

function Comparison({data:d}){
  return <article className="surface simulator-scores">
    <p className="section-label">Saved simulator studies · Revision 11.2 · Development evidence</p>
    <p className="distinction">The formal native Flower experiments used no learned intervention. Demo telemetry cannot establish model accuracy or operational superiority.</p>
    <div><section><h3>Held-out classification</h3>
      <p>{d.observations.toLocaleString('en-US')} observations · {d.seeds} held-out seeds · Uncalibrated predictions</p>
      <div className="archive-scroll"><table><thead><tr><th>Model</th><th>Macro-F1</th><th>Balanced accuracy</th><th>Coverage</th></tr></thead>
        <tbody>{d.models.map(m=><tr key={m.name}><td>{m.name}</td><td>{m.f1.toFixed(3)}</td><td>{m.balanced.toFixed(3)}</td><td>{(100*m.coverage).toFixed(1)}%</td></tr>)}</tbody></table></div>
      <p>The shared encoder recognized {d.recognized}/{d.crashes} crash observations but called {d.confused}/{d.links} link failures crashes. Coverage measures how often the classifier accepts a prediction. A high F1 does not imply frequent intervention.</p>
    </section>
    <section><h3>Separate operational study</h3>
      <p>Shared model · {d.predicted} predictions, {d.ambiguous} ambiguous. Of {d.eligible} remaining, {d.entropy} failed the entropy check and {d.threshold} fell below the action threshold.</p>
      <div className="archive-scroll"><table><thead><tr><th>Policy</th><th>Unnecessary handovers</th><th>Trials</th></tr></thead>
        <tbody>{d.policies.map(m=><tr key={m.name}><td>{m.name}</td><td>{m.handovers}</td><td>{m.trials}</td></tr>)}</tbody></table></div>
      <p>Installed timeout extensions · {d.installed}. Superseded · {d.superseded}. The shared policy did not reduce unnecessary handovers relative to standard Raft.</p>
    </section></div>
    <p>Macro-F1 averages the three class F1 scores. Balanced accuracy averages their recall. Coverage is the share of predictions accepted by the classifier’s selection rule, before separate operational checks.</p>
    <details><summary>Verified simulator sources · Separate from the native Flower cohorts</summary>
      <p>{d.directory} · Commit {d.commit}</p>
      {Object.entries(d.files).map(([file,hash])=><p key={file}>{file} · SHA-256 {hash}</p>)}</details>
  </article>
}
export const Studies=memo(function Studies(){
  return <Evidence path="classifiers">{data=><Comparison data={data}/>}</Evidence>
})

export function Runtime({mission:m,evidence}){
  const [api,status]=useState('Checking')
  useEffect(()=>{
    let active=true
    async function check(){
      try{
        const response=await fetch('/api/dashboard-info',{cache:'no-store',signal:AbortSignal.timeout(4500)})
        const info=await response.json()
        if(active)status(response.ok&&info.release==='12.5'?'Reachable':'Check version')
      }catch{if(active)status('Unavailable')}
    }
    check()
    const timer=setInterval(check,10000)
    return ()=>{active=false;clearInterval(timer)}
  },[])
  const sdk=m.state?.flower_runtime
  const items=[['Backend',api],['WebSocket',m.connected?'Connected':'Reconnecting'],
    ['Flower SDK',!m.connected||!sdk?'Unknown':sdk.fallback?'Fallback shim':sdk.available?'v'+sdk.version:'Unavailable'],
    ['Native overview',evidence.error?'Unavailable':evidence.result?'Verified on load':'Checking'],
    ['Demo checks',!m.verification?'Not run':m.verification.passed?'Passed':'Review failures']]
  return <dl className="runtime-strip col-span-12">{items.map(([k,v])=><div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
}
