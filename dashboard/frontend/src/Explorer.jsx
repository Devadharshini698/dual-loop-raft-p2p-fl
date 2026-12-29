import { Fragment, memo, useState } from 'react'
import { ChevronDown, ChevronRight, Download, Search } from 'lucide-react'
import { Evidence, Scope, CopyText, Select, StatRow, Tabs, Verdict } from './Archive'
import { fmt, filters, emptyFilters, selectTrials, progress, description, reassessed, exportCSV, code, cases } from './formal'
import { EvidenceSummary } from './Overview'
import MatchedStudy from './MatchedStudy'

const columns={id:'Configuration',seed:'Seed',mode:'Mode',progress:'Durable rounds',members:'Members',
  acknowledged:'Receipts',frame_bytes:'Frame bytes',outcome:'Outcome'}
const count=8
const cohortNames={R:'Process recovery',M:'Repeated delivery',X:'Extended boundaries'}

function Detail({t,data}){
  const category=data.labels[code(t)] || cases[code(t)] || cohortNames[t.id[0]]
  const facts=[['Cohort',t.id[0]+' · '+cohortNames[t.id[0]]],['Seed / mode',t.seed+' / '+t.mode],
    ['Progress',fmt(progress(t))+'%'],['Physical positions',t.physical_manifests],
    ['Applied members',t.members],['Reconciled',t.acknowledged],['Pending',t.pending],
    ['Reference comparisons',t.compared_rounds],['Max absolute error',t.max_abs_error],
    ['App frame bytes',t.frame_bytes],['Duplicate applications',t.duplicate_logical_observed],
    ['Unauthorized applications',t.unauthorized_observed]]
  return <div className="trial-detail">
    <div className="trial-title"><CopyText value={t.id} label="experiment identifier"/> {category}</div>
    <Verdict trial={t}/>
    <dl className="trial-facts">{facts.map(([label,v])=><div key={label}><dt>{label}</dt><dd>{fmt(v)}</dd></div>)}</dl>
    <p>Latest checkpoint SHA-256 <CopyText value={t.checkpoint_sha256} label="checkpoint digest"/></p>
    {t.assessed==='timeout'&&<p>Healthy N2 infrastructure timeout. Only round 1 persisted. The underlying socket failure remains unresolved.</p>}
    {t.id==='X/C14'&&<p>D7 shares this execution. It is counted once.</p>}
    <small>FINAL_RESULTS.json · data/rounds.csv · members.csv · receipts.csv · frames.csv · {data.commit.slice(0,12)}</small>
  </div>
}

function download(rows){
  const url=URL.createObjectURL(new Blob([exportCSV(rows)],{type:'text/csv;charset=utf-8'}))
  const link=document.createElement('a')
  link.href=url
  link.download='revision-11.8b-filtered.csv'
  link.click()
  setTimeout(()=>URL.revokeObjectURL(url),1000)
}

function Inventory({data}){
  const [criteria,set]=useState(emptyFilters)
  const [sort,order]=useState({key:'id',desc:false})
  const [page,turn]=useState(0)
  const [detail,open]=useState(null)
  const rows=selectTrials(data.trials,criteria,sort)
  const change=(k,v)=>{set({...criteria,[k]:v});turn(0);open(null)}
  const choices=(name,k,items,all)=><Select name={name} value={criteria[k]} set={v=>change(k,v)} items={items} all={all}/>
  const seeds=[...new Set(data.trials.map(t=>t.seed))].sort()
  const pages=Math.max(1,Math.ceil(rows.length/count))
  return <section className="surface exp-grid">
    <div className="archive-row"><h3>Formal configurations <b>{rows.length} / {data.trials.length}</b></h3>
      <button onClick={()=>download(rows)} disabled={!rows.length}><Download size={15}/> Export filtered CSV</button></div>
    <div className="trial-filters">
      <label><Search size={16}/><input type="search" aria-label="Experiment ID" placeholder="Search ID, e.g. C9" value={criteria.query} onChange={e=>change('query',e.target.value)}/></label>
      {choices('Cohort','cohort',['R','M','X'],'All cohorts')}
      {choices('Seed','seed',seeds,'All seeds')}
      {choices('Mode','mode',['N0','N1','N2'],'All modes')}
      {choices('Outcome','outcome',Object.keys(filters))}
      <button onClick={()=>{set(emptyFilters);turn(0);open(null)}}>Clear</button>
    </div>
    <div className="archive-scroll"><table><thead><tr>{Object.entries(columns).map(([k,title])=>
      <th key={k} aria-sort={sort.key!==k?'none':sort.desc?'descending':'ascending'}>
        <button onClick={()=>{order({key:k,desc:k===sort.key&&!sort.desc});turn(0);open(null)}}>{title} {k===sort.key?(sort.desc?'↓':'↑'):'↕'}</button>
      </th>)}</tr></thead>
      <tbody>{rows.slice(page*count,(page+1)*count).map(t=>{
        const active=detail===t.id
        return <Fragment key={t.id}><tr className={'trial-row'+(active?' expanded':'')} onClick={()=>open(active?null:t.id)}>
          <td><button aria-expanded={active}>{active?<ChevronDown size={15}/>:<ChevronRight size={15}/>}{t.id}</button></td>
          <td>{t.seed}</td><td>{t.mode}</td>
          <td><span className="trial-progress"><i><i style={{width:progress(t)+'%'}}/></i>{t.completed}/{t.target}</span></td>
          <td>{fmt(t.members)}</td><td>{fmt(t.acknowledged)}</td><td>{fmt(t.frame_bytes)}</td>
          <td className={t.full?'ok':'warn'}>{description(t)}{reassessed(t)&&<span title="Original verdict reviewed"> *</span>}</td>
        </tr>{active&&<tr><td colSpan={8}><Detail t={t} data={data}/></td></tr>}</Fragment>
      })}</tbody>
    </table></div>
    {!rows.length&&<p role="status">No matching configurations. Clear or change the filters.</p>}
    <div className="archive-row pager"><small>* Reassessed · N/A means unavailable or inapplicable. Frame bytes exclude Raft UDP and Flower gRPC.</small>
      <div><button disabled={!page} onClick={()=>turn(page-1)}>Previous</button> {page+1} / {pages} <button disabled={page+1>=pages} onClick={()=>turn(page+1)}>Next</button></div></div>
    <small>R · Process recovery &nbsp; M · Repeated delivery &nbsp; X · Extended boundaries &nbsp; | &nbsp; N0 · Ordinary Flower &nbsp; N1 · Direct &nbsp; N2 · Relay enabled</small>
  </section>
}

function Integrity({data}){
  const s=data.totals
  return <section className="surface fact-sheet">
    <h3>Model integrity across {s.runs} configurations</h3>
    <StatRow items={[[ 'Full training',s.full+' / '+s.runs],['Latest checkpoint records',s.current],
      ['Reconstructed checkpoints',s.completed],['Raft positions',s.physical_manifests],['Exact reference matches',s.exact+' / '+s.compared]]}/>
    <p>The archive retains a current model digest for each run with at least one publication. The audit reconstructed the earlier rounds. A comparison uses the healthy reference at the same seed and logical round.</p>
    <h3>Which contributions could receive a receipt?</h3>
    <div className="receipt-math">{fmt(s.members)} applied − {s.ordinary} ordinary Flower = {fmt(s.eligible)} eligible</div>
    <p>All {fmt(s.acknowledged)} eligible adapter memberships had matched receipts. The {s.pending} pending records are separate submissions. Ordinary N0 clients have no adapter receipt step.</p>
    <StatRow items={[[ 'Observed duplicate durable applications',s.duplicate_logical_observed],['Observed unauthorized applications',s.unauthorized_observed]]}/>
    <p>These counts describe the audited durable records. They cannot establish a universal exactly-once guarantee.</p>
    <h3>Repeated positions, one logical effect each</h3>
    {data.repeated.map(r=><p key={r.id}><strong>{r.id} · Round {r.logical}</strong> &nbsp; {r.positions.join(' and ')} (index @ term) authorized the same membership. One checkpoint persisted for the round.</p>)}
  </section>
}

export function Leadership({data}){
  const [selected,set]=useState('X/C12')
  const rows=data.leadership, r=rows.find(x=>x.id===selected)
  const max=Math.max(...rows.flatMap(x=>[x.checkpoint,x.election??0]))
  const bar=(n,color)=><div className="leader-bar">{n!=null&&<i style={{background:color,width:(n/max*100)+'%'}}/>}{n==null?'N/A':n+' ms'}</div>
  return <section className="surface fact-sheet">
    <h3>Leadership and checkpoint timing</h3>
    <p>Milliseconds from the recorded process stop observation. Select a configuration to inspect its sequence.</p>
    <div className="archive-scroll"><table className="leader-table"><thead><tr><th>Case</th><th>Successor election</th><th>Target checkpoint</th></tr></thead>
    <tbody>{rows.map(x=><tr key={x.id} className={'trial-row'+(x.id===selected?' expanded':'')} onClick={()=>set(x.id)}>
      <td><button aria-pressed={x.id===selected}>{x.id}</button></td><td>{bar(x.election,'var(--violet)')}</td><td>{bar(x.checkpoint,'var(--mint)')}</td></tr>)}</tbody></table></div>
    <h4>{r.id} · {data.labels[r.id.slice(2)]} · Round {r.target}</h4>
    <p>Term {r.terms.replaceAll('|',' → ')} · {r.leaders.replaceAll('|',' → ')} · Server observed authorization at {r.authorization} ms. The checkpoint persisted at {r.checkpoint} ms.</p>
    {selected==='X/C12'&&<p>The manifest was committed before the leader exited. Publication used this existing authorization and could precede the election at {r.election} ms.</p>}
    <small>L2 and CF6 restored a majority in the same term. N/A means no replacement election. Source · data/leadership.csv and rounds.csv</small>
  </section>
}

function Results({data,evidence,initial}){
  const [tab,set]=useState(initial||'Explorer')
  const [showStudies,show]=useState(false)
  return <div className="archive">
    <Tabs value={tab} set={set} items={['Explorer','Model integrity','Leadership','Cohort summary']}/>
    {tab==='Explorer'&&<Inventory data={data}/>}
    {tab==='Model integrity'&&<Integrity data={data}/>}
    {tab==='Leadership'&&<Leadership data={data}/>}
    {tab==='Cohort summary'&&<EvidenceSummary evidence={evidence}/>}
    <Scope data={data}/>
    <details className="archive-scope" onToggle={e=>show(e.currentTarget.open)}><summary>Separate simulation studies · Outside the 70 native configurations</summary>{showStudies&&<MatchedStudy/>}</details>
  </div>
}

export default memo(function Explorer({evidence,cue}){
  return <Evidence path="records">{data=><Results key={cue?.id} initial={cue?.page==='results'?cue.preset:null} data={data} evidence={evidence}/>}</Evidence>
})
