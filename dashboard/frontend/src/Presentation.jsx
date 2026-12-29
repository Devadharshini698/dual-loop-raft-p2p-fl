import { useEffect, useState } from 'react'
import { ArrowLeft, ArrowRight, Maximize, NotepadText, Presentation, RotateCcw, X } from 'lucide-react'
import { guide, shortcut } from './tour'
import { EvidenceSummary } from './Overview'

function expand() {
  try { document.documentElement.requestFullscreen?.().catch(()=>{}) } catch { /* windowed mode remains active */ }
}

export function usePresentation(page, mission, navigate) {
  const [on,show]=useState(false)
  const [notes,toggle]=useState(false)
  const [full,fullscreen]=useState(false)
  const [step,set]=useState(-1)
  const [cue,select]=useState(null)
  const exit=()=>{
    if(document.fullscreenElement)document.exitFullscreen().catch(()=>{})
    fullscreen(false);toggle(false);show(false)
  }
  const start=e=>{
    e.currentTarget.blur()
    if(page==='overview'){set(0);window.scrollTo(0,0)}
    else set(-1)
    show(true);expand()
  }
  const go=i=>{
    if(!guide[i])return
    document.activeElement?.blur()
    const [target,,,preset,stage]=guide[i]
    if(target==='simulation')mission.chooseScenario(preset)
    else if(mission.state?.playing)mission.control('pause')
    set(i);select(old=>({page:target,preset,stage,id:(old?.id||0)+1}))
    navigate(target)
  }
  useEffect(()=>{
    if(!on)return
    const screen=()=>{
      fullscreen(Boolean(document.fullscreenElement))
      if(!document.fullscreenElement){show(false);toggle(false)}
    }
    const key=e=>{
      const action=shortcut(e)
      if(!action||document.querySelector('dialog[open],[aria-modal=true]'))return
      if(action==='exit')exit()
      else if(action==='toggle'){
        const button=document.querySelector('.desk [data-playback]')
        if(!button)return
        button.click()
      }else go(step+action)
      e.preventDefault()
    }
    document.addEventListener('fullscreenchange',screen)
    window.addEventListener('keydown',key)
    window.addEventListener('hashchange',exit)
    return ()=>{
      document.removeEventListener('fullscreenchange',screen)
      window.removeEventListener('keydown',key)
      window.removeEventListener('hashchange',exit)
    }
  },[on,step,mission.state?.playing,mission.control,mission.chooseScenario])
  return {on,full,start,exit,step,notes,toggle,go,cue}
}

export function PresentButton({tour}){
  return <button className="present-button" onClick={tour.start}><Presentation size={17}/>Presentation Mode</button>
}

export function Bar({tour:t,label,page}){
  if(!t.on)return null
  const i=t.step
  const tag=['simulation','recovery','telemetry'].includes(page)?'Illustrative':page==='diagnostics'?'Runtime':'Recorded evidence'
  return <div className="present-bar">
    <div className="tour-row" onClick={e=>{if(e.detail)e.target.closest('button')?.blur()}}>
      <div className="tour-title" aria-live="polite"><small>{i<0?'Free view':`Step ${String(i+1).padStart(2,'0')} / ${guide.length}`} · {tag}</small>
        <strong>{guide[i]?.[1] || label}</strong></div>
      {i>=0&&<button onClick={()=>t.toggle(!t.notes)} aria-pressed={t.notes}><NotepadText size={16}/>Presenter Notes</button>}
      {!t.full&&<button aria-label="Request fullscreen" title="Request fullscreen" onClick={expand}><Maximize size={16}/></button>}
      <button onClick={()=>t.go(0)} title="Restart presentation" aria-label="Restart presentation"><RotateCcw size={16}/>{i<0?'Start tour':'Restart'}</button>
      <button disabled={i<=0} onClick={()=>t.go(i-1)}><ArrowLeft size={16}/>Previous</button>
      <button className="forward" disabled={i===guide.length-1} onClick={()=>t.go(i+1)}>Next<ArrowRight size={16}/></button>
      <button onClick={t.exit} title="Exit presentation (Esc)"><X size={16}/>Exit</button>
    </div>
    {t.notes&&i>=0&&<aside className="tour-note">{guide[i][2]}<button aria-label="Dismiss notes" onClick={()=>t.toggle(false)}><X size={16}/></button></aside>}
  </div>
}

export function Conclusion({evidence}){
  if(!evidence.result)return <EvidenceSummary evidence={evidence}/>
  const {schedules,costs,totals:t}=evidence.result
  const sum=key=>schedules.reduce((n,s)=>n+s[key],0)
  const d=sum('direct'), r=sum('relay'), total=sum('target')
  const rows=[
    ['Direct progress',d+' / '+total],['Relay-enabled progress',r+' / '+total],
    ['Additional rounds','+'+(r-d)],['Progress difference',((r-d)*100/total).toFixed(1)+' pp'],
    ['Additional adapter traffic',(costs.N2-costs.N1).toLocaleString('en-US')+' B'],
    ['Recovered after resubmission',t.recovered+' / '+t.interrupted],
    ['Exact reference matches',t.exact+' / '+t.compared],
    ['Duplicate applications observed',t.duplicate_logical_observed],
    ['Unauthorized applications observed',t.unauthorized_observed]]
  return <section className="takeaway">
    <h2>A transport response alone cannot establish whether a federated contribution affected the durable model.</h2>
    <p>Contribution identity, authorized membership, checkpoint publication and receipt reconciliation provide the evidence needed to resolve that outcome.</p>
    <dl>{rows.map(([k,v])=><div className="surface" key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
    <p>Progress and traffic cover {schedules.length} paired schedules with different delivery retry budgets. The interrupted runs required explicit runner resubmission. Integrity counts cover the recorded native cohorts.</p>
    <p><strong>Scope</strong> · Single host, trusted participants, surviving local storage, five fixed clients, synthetic training and limited native seeds. These observations do not establish a universal exactly-once guarantee.</p>
  </section>
}
