import { useCallback, useEffect, useRef, useState } from 'react'
import { ArrowUpRight, BadgeCheck, ChartNoAxesColumn, CircleAlert, CopyCheck, Database,
  FileCheck2, GitCommitHorizontal, Info, Layers3, ListChecks, Network, RefreshCcw, RotateCcw,
  Route, ShieldCheck, TrendingUp, X } from 'lucide-react'

export const number = n => n.toLocaleString('en-US', { maximumFractionDigits: 2 })
const ratio = (n,total) => number(n*100/total) + '%'
const signed = n => (n>0 ? '+' : '') + number(n)

export function useEvidence() {
  const [data, setData] = useState({})
  const [attempt, setAttempt] = useState(0)
  const retry = useCallback(() => { setData({}); setAttempt(x => x+1) }, [])
  useEffect(() => {
    const controller = new AbortController()
    async function load() {
      try {
        const r = await fetch('/api/research-overview', { signal: controller.signal, cache:'no-store' })
        const result = await r.json()
        if (!r.ok) throw new Error(result.detail)
        setData({ result, retry })
      } catch (err) {
        if (!controller.signal.aborted) setData({ error:err.message, retry })
      }
    }
    load()
    return () => controller.abort()
  }, [attempt, retry])
  return data
}

function Unavailable({ evidence }) {
  if (!evidence.error) return <p role="status" className="panel">Checking the saved native evidence…</p>
  return <section className="surface unavailable" role="alert">
    <h3><CircleAlert/>Verified results unavailable</h3>
    <p>{evidence.error}</p><code>results/revision11/11_8b/final/</code>
    <button onClick={evidence.retry}><RefreshCcw size={16}/>Check again</button>
  </section>
}

export function SourceButton({ evidence }) {
  const dialog = useRef(null)
  const result = evidence.result
  if (!result) return <span className="mode demo">{evidence.error ? 'Evidence unavailable' : 'Checking evidence'}</span>
  return <>
    <button className="mode verified" onClick={()=>dialog.current.showModal()} aria-haspopup="dialog">
      <BadgeCheck size={17}/>Verified native results<Info size={14}/></button>
    <dialog className="source-modal" ref={dialog} aria-labelledby="source-title" onClick={e=>{if(e.target===dialog.current) dialog.current.close()}}>
      <div>
        <h3 id="source-title"><ShieldCheck/>Evidence sources<button aria-label="Close sources" onClick={()=>dialog.current.close()}><X size={20}/></button></h3>
        <p>Recorded single-host experiments with surviving local storage. The simulation WebSocket is independent of these measurements.</p>
        <h4>Verified against the published SHA-256 manifest</h4>
        <code>{result.path}/</code>
        {result.sources.map(file => <p key={file} className="file"><FileCheck2 size={16}/>{file}</p>)}
        <code>SHA256SUMS · {result.manifest}</code>
        <p>Training progress counts scheduled rounds with durable checkpoints. Recovered runs required explicit resubmission by the runner.</p>
        <a href={`https://github.com/Devadharshini698/dual-loop-raft-p2p-fl/tree/${result.commit}/${result.path}`} target="_blank" rel="noreferrer">
          <GitCommitHorizontal size={18}/>View frozen export · {result.commit.slice(0,7)} <ArrowUpRight size={17}/></a>
      </div>
    </dialog>
  </>
}

function Hint({ children }) {
  return <span className="hint" tabIndex={0} role="note" aria-label={children}>
    <Info size={14}/><span role="tooltip">{children}</span></span>
}

function Card({ icon: Icon, name, stat, note, hint, amount, tone }) {
  return <article className={`surface headline ${tone}`}>
    <div><h3>{name}<Hint>{hint}</Hint></h3>
      <strong>{stat}</strong><p>{note}</p></div>
    <div className="dial" aria-hidden="true">
      <svg viewBox="0 0 80 80"><circle cx="40" cy="40" r="35"/>
        <circle cx="40" cy="40" r="35" pathLength="100" strokeDasharray={Math.abs(amount)+' 100'}/></svg>
      <Icon size={25} strokeWidth={1.8}/>
    </div>
  </article>
}

function Outcome({ icon: Icon, title, metric, note, hint }) {
  return <div className="finding">
    <div><Icon size={17}/>{title}<Hint>{hint}</Hint></div>
    <strong>{metric}</strong>
    <p>{note}</p>
  </div>
}

function Outcomes({ totals:t }) {
  return <section className="surface outcomes">
    <h3><ShieldCheck/>Recovery & integrity</h3>
    <Outcome icon={RotateCcw} title="Interrupted runs recovered" metric={<>{t.recovered} <small>/ {t.interrupted}</small></>}
      note="Explicit runner resubmission" hint="C3, C9 and C10 over five seeds. Recovery required a complete, verified match to the healthy model trajectory."/>
    <Outcome icon={CopyCheck} title="Reference checkpoint agreement" metric={<>{t.exact} <small>/ {t.compared}</small></>}
      note="Exact numerical matches" hint="Every available nonreference checkpoint is compared to its same-seed healthy round. Incomplete runs retain their measured prefix."/>
    <Outcome icon={Layers3} title="Duplicate applications observed" metric={t.duplicate_logical_observed}
      note="Within audited durable model records" hint="Repeated Raft positions may describe the same logical application. This is an observation in the recorded runs."/>
  </section>
}

const names = [['Healthy'],['Single','refusal'],['Alternating','refusals'],['Consecutive','refusals'],
  ['Rotating','client'],['Two clients'],['Both routes','unavailable'],['Restoration']]

function Group({ row, index }) {
  const { name, target, direct, relay } = row
  return <div tabIndex={0} className="pair" role="group" aria-label={`${name}. N1 ${direct} of ${target}. N2 ${relay} of ${target}.`}>
    <div className="bars">{[direct,relay].map((n,i)=>
      <div key={i} className={i ? 'bar relay' : 'bar direct'} style={{height:100*n/target+'%'}}>
        <b>{ratio(n,target)}</b>
      </div>)}</div>
    <div className="x-name">{names[index].map(line=><span key={line}>{line}</span>)}</div>
    <div role="tooltip" className="bar-tip">
      <strong>{row.key} · {name}</strong>
      <span>Direct <b>{direct}/{target} rounds</b></span>
      <span>Relay <b>{relay}/{target} rounds</b></span>
      <span>Difference <b>{signed(relay-direct)} checkpoints</b></span>
    </div>
  </div>
}

function ScheduleChart({ schedules, costs }) {
  return <section className="surface plot">
    <div className="plot-top">
      <h3><ChartNoAxesColumn/>Training progress by failure schedule</h3>
      <div className="plot-key"><span><i className="direct"/>N1 Direct</span><span><i className="relay"/>N2 Relay</span></div>
    </div>
    <p className="plot-caption">Share of scheduled rounds with a durable checkpoint · Single host · Seed {schedules[0].seed} · {schedules.length} paired schedules</p>
    <div className="chart">
      <div className="scale" aria-hidden="true">{[100,75,50,25,0].map(v=><div key={v} style={{top:(100-v)+'%'}}><span>{v}%</span></div>)}</div>
      {schedules.map((s,i)=><Group key={s.key} row={s} index={i}/>)}
    </div>
    <div className="costs">
      <div className="cost-title"><Network size={17}/>Adapter-frame bytes<Hint>Includes measured frame sends, relay legs and receipt exchanges. Excludes Flower gRPC, Raft UDP and transport overhead.</Hint></div>
      <span><i className="direct"/>Direct <b>{number(costs.N1)}</b></span>
      <span><i className="relay"/>Relay <b>{number(costs.N2)}</b></span>
      <span>Additional <b>{signed(costs.N2-costs.N1)}</b></span>
    </div>
    <p className="tradeoff">Relay delivery changes both the route and retry budget. Longer runs also generate more traffic.</p>
  </section>
}

export function EvidenceSummary({ evidence }) {
  if (!evidence.result) return <Unavailable evidence={evidence}/>
  const { totals:t, cohorts } = evidence.result
  const facts = [['Formal configurations', t.runs], ['Full training completions', t.full],
    ['Logical checkpoints', t.completed], ['Physical Raft log positions', t.physical_manifests],
    ['Applied memberships', t.members], ['Reconciled acknowledgements', t.acknowledged],
    ['Pending client records', t.pending], ['Unauthorized applications', t.unauthorized_observed]]
  return <section className="surface summary">
    <div className="inventory">
      <h3><Database/>Evidence summary<Hint>Formal configurations only. Counts include reconstructed prefixes of unfinished runs. Unauthorized applications refer to audited durable records.</Hint></h3>
      <dl>{facts.map(([label,value])=><div key={label}><dd>{number(value)}</dd><dt>{label}</dt></div>)}</dl>
    </div>
    <div className="cohorts">
      <h3><ListChecks/>Experimental cohorts</h3>
      <table><thead><tr><th>Cohort</th><th>Full runs</th><th>Checkpoints</th></tr></thead>
        <tbody>{cohorts.map(c=><tr key={c.name}><td>{c.name}</td><td>{c.full} / {c.runs}</td><td>{c.checkpoints} / {c.target}</td></tr>)}</tbody>
      </table>
      <p>A safe stop can pass a safety check without completing training.</p>
    </div>
  </section>
}

export default function Overview({ evidence }) {
  if (!evidence.result) return <Unavailable evidence={evidence}/>
  const { totals, schedules, costs } = evidence.result
  const sum = key => schedules.reduce((acc,row) => acc+row[key],0)
  const target=sum('target'), d=sum('direct'), r=sum('relay'), gain=(r-d)*100/target
  return <div className="overview">
    <div className="headline-grid">
      <Card tone="direct" icon={Route} name="Direct training progress" stat={ratio(d,target)} amount={100*d/target}
        note={`${d} / ${target} scheduled rounds`} hint="N1 uses direct delivery. Progress counts durable checkpoints across all scheduled rounds, including rounds missed after early stops."/>
      <Card tone="relay" icon={Network} name="Relay-enabled training progress" stat={ratio(r,target)} amount={100*r/target}
        note={`${r} / ${target} scheduled rounds`} hint="N2 allows one additional relay attempt per fit call after transport failure. The denominator includes all planned rounds."/>
      <Card tone="gain" icon={TrendingUp} name="Progress improvement" stat={<>{signed(gain)} <small>percentage points</small></>} amount={gain}
        note={`${r-d} additional checkpoints`} hint="Percentage points of training progress gained by N2 relative to N1. These rates measure completion, not model accuracy."/>
    </div>
    <div className="outcome-grid"><ScheduleChart schedules={schedules} costs={costs}/><Outcomes totals={totals}/></div>
    <EvidenceSummary evidence={evidence}/>
  </div>
}
