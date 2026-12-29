import { useEffect, useState } from 'react'
import { BarChart3, Check, FlaskConical, X } from 'lucide-react'
import { PanelTitle } from './BrainMonitor'

const apiRoot = ''

export default function VerificationPanel({ state, verification }) {
  const [tab, setTab] = useState('checks')
  const [results, setResults] = useState(null)
  useEffect(() => { fetch(`${apiRoot}/api/rq-results`).then((response) => response.json()).then(setResults).catch(() => setResults({qualification:'Experiment unavailable'})) }, [])
  useEffect(() => { if (verification) setTab('checks') }, [verification])
  return <section className="panel col-span-12">
    <PanelTitle kicker="Illustrative checks & saved simulation" title="Verification & benchmark explorer" aside={verification ? `${verification.checks.filter(item => item.status === 'PASS').length}/${verification.checks.length} DEMO CHECKS PASSED` : 'SAVED ARTIFACTS'} />
    <div className="tab-bar">
      <button className={tab === 'checks' ? 'active' : ''} onClick={() => setTab('checks')}><Check size={14}/>10-check verification</button>
      <button className={tab === 'rq' ? 'active' : ''} onClick={() => setTab('rq')}><BarChart3 size={14}/>Saved simulation results</button>
    </div>
    {tab === 'checks' ? <CheckTable checks={verification?.checks || state.judge_checks}/> : <ResearchExplorer results={results}/>}
  </section>
}

function CheckTable({ checks }) {
  return <div className="check-grid">{checks.map((check, index) => {
    const passed = check.status === 'PASS'
    return <div className={`check-row ${passed ? '' : 'failed'}`} key={check.name}>
    <span className="check-number">{String(index + 1).padStart(2, '0')}</span>
    <div><strong>{check.name}</strong><small>{check.observed}</small></div>
    <b className={passed ? '' : 'fail'}>{passed ? <Check size={12}/> : <X size={12}/>} {check.status}</b>
  </div>})}</div>
}

function ResearchExplorer({ results }) {
  if (!results) return <p>Loading experiment…</p>
  if (!results.metrics?.length) return <p>{results.qualification || results.detail}</p>
  return <div className="study-scroll">
    <p>Simulation · seed {results.seed} · Git HEAD {results.provenance.git_commit || 'unavailable'} · run {results.run_id}</p>
    <p>RQ5 handovers count replacement leaders during link faults. Crash stalls include completed trials only. RQ3 counts five predictions per test example.</p>
    <p>{results.provenance.measurement_method}</p>
    <table><thead><tr><th>Study</th><th>Variant</th><th>Metric</th><th>Value</th><th>Unit</th></tr></thead>
      <tbody>{results.metrics.map(row => <tr key={[row.rq,row.variant,row.metric].join('/')}>
        <td>{row.rq}</td><td>{row.variant}</td><td>{row.metric}</td><td>{row.value ?? 'Unavailable'}</td><td>{row.unit}</td>
      </tr>)}</tbody>
    </table>
  </div>
}
