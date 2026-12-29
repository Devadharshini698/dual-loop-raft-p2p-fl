import { useEffect, useState } from 'react'
import { Copy, Check, Database, ShieldCheck } from 'lucide-react'
import { fmt, pretty } from './formal'
import './archive.css'

export function Evidence({path,children}) {
  const [state,set]=useState({})
  const [attempt,retry]=useState(0)
  useEffect(()=>{
    const controller=new AbortController()
    fetch('/api/formal-'+path,{signal:controller.signal,cache:'no-store'})
      .then(async r=>{
        const data=await r.json()
        if (!r.ok) throw new Error(data.detail || 'The export could not be verified.')
        if (!controller.signal.aborted) set({data})
      }).catch(error=>{if(!controller.signal.aborted)set({error:error.message})})
    return ()=>controller.abort()
  },[path,attempt])
  if(state.error) return <div className="archive-error" role="alert">Evidence unavailable · {state.error}
    <button onClick={()=>{set({});retry(n=>n+1)}}>Check again</button></div>
  if(!state.data) return <p className="notice" role="status">Verifying the archived {path}…</p>
  return children(state.data)
}

export function Tabs({value,set,items}) {
  return <div className="archive-tabs">{items.map(name=>
    <button key={name} aria-pressed={name===value} onClick={()=>set(name)}>{name}</button>)}</div>
}

export function Banner(){
  return <div className="archive-banner"><Database size={16}/> Recorded experimental evidence
    <span>Revision 11.8B</span><span>Single-host native execution</span></div>
}

export function Select({name,value,set,items,all}) {
  return <select aria-label={name} title={name} value={value} onChange={e=>set(e.target.value)}>
    {all&&<option value="">{all}</option>}
    {items.map(v=><option key={v} value={v}>{name==='Seed'?'Seed ':''}{v}</option>)}
  </select>
}

export function CopyText({value,label}){
  const [status,set]=useState('')
  if(value==null) return 'N/A'
  async function copy(){
    try{await navigator.clipboard.writeText(value);set('Copied')}
    catch{set('Select and copy manually')}
  }
  return <span className="copy-value"><code>{value}</code>
    <button aria-label={'Copy '+label} title={'Copy '+label} onClick={copy}>{status==='Copied'?<Check size={14}/>:<Copy size={14}/>}{status}</button></span>
}

export function Verdict({trial:t}) {
  return <dl className="verdict">
    <div><dt>Original verifier</dt><dd>{pretty(t.original_state)}</dd></div>
    <div><dt>Final assessment</dt><dd>{pretty(t.assessed)}</dd></div>
    <div><dt>Durable rounds</dt><dd>{t.completed}/{t.target} · {t.full?'Complete':'Incomplete'}</dd></div>
  </dl>
}

export function Scope({data}) {
  return <details className="archive-scope">
    <summary><ShieldCheck size={17}/> Study scope &amp; limitations · Single Windows host · Synthetic workload</summary>
    <p>Five required Flower clients and five Raft voters shared a single Windows host. The study assumes trusted participants and surviving local storage. The runner explicitly resubmitted interrupted jobs. Host loss and autonomous restart were outside this test.</p>
    <p>The delivery comparison uses one seed. N2 changes both route and retry budget relative to N1. These trials establish neither learned recovery superiority nor universal exactly-once execution. The cohorts have different designs and stopping conditions.</p>
    <p>Evidence checked against SHA256SUMS · <a href={'https://github.com/Devadharshini698/dual-loop-raft-p2p-fl/tree/'+data.commit+'/results/revision11/11_8b/final'} target="_blank" rel="noreferrer">Open pinned publication ↗</a></p>
    <p>{data.sources.join(' · ')}</p>
  </details>
}

export function StatRow({items}){
  return <dl className="audit-strip">{items.map(([name,value])=>
    <div key={name}><dt>{name}</dt><dd>{typeof value==='number'?fmt(value):value}</dd></div>)}</dl>
}
