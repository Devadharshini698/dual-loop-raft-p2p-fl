import { useEffect, useState } from 'react'
import { PanelTitle } from './BrainMonitor'

const names = {
  current_gate: 'Current gate',
  fixed_buffer: 'Fixed witness wait',
  work_aware: 'Work-aware wait',
  witness_history: 'Work-aware wait with witness history',
}
const stages = { ready: 'Update ready', training: 'Still training', all: 'All interruptions' }
const time = value => value === '' ? '—' : `${Number(Number(value).toFixed(2))} ms`

export default function RecoveryComparison() {
  const [result, setResult] = useState(null)
  const [stage, setStage] = useState('ready')
  const [scenario, setScenario] = useState('')
  useEffect(() => {
    const request = new AbortController()
    fetch('/api/recovery-comparison', { signal: request.signal })
      .then(response => {
        if (!response.ok) throw new Error('Recovery results unavailable.')
        return response.json()
      })
      .then(setResult)
      .catch(error => { if (error.name !== 'AbortError') setResult({ error: error.message }) })
    return () => request.abort()
  }, [])

  const sample = result?.trials?.filter(row => stage === 'all' || (row.training_ms === '0') === (stage === 'ready')) ?? []
  const key = row => [row.seed, row.fault, row.training_ms].join('/')
  const options = sample.filter(row => row.policy === 'current_gate')
  const selected = options.some(row => key(row) === scenario) ? scenario : options[0] && key(options[0])
  const observation = options.find(row => key(row) === selected)

  return <section id="recovery-comparison" className="panel col-span-12">
    <PanelTitle kicker={result?.historical ? 'HISTORICAL SIMULATION' : 'SAVED CLASSIFIER REPLAY'} title="Recovering a federated training round"/>
    {result?.trials && <p>Seeds {Array.from(new Set(result.trials.map(row => row.seed))).join(', ')}</p>}
    <p>Held-out simulated faults. Completion time runs from the interruption to the next valid shared model.</p>
    {result?.error && <p role="alert">{result.error}</p>}
    {!result && <p>Loading results…</p>}
    {result?.summary && <>
      <label>Training stage <select value={stage} onChange={event => setStage(event.target.value)}>
        {Object.entries(stages).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
      </select></label>
      <div style={{ overflowX: 'auto' }}><table cellPadding="8"><thead><tr>
        <th>Policy</th><th>Median</th><th>95th percentile</th><th>Completed</th><th>Correct actions / actions taken</th><th>Unnecessary handovers</th><th>Duplicates applied</th>
      </tr></thead><tbody>{result.summary.filter(row => row.stage === stage).map(row => <tr key={row.policy}>
        <th scope="row">{names[row.policy]}</th><td>{time(row.median_ms)}</td><td>{time(row.p95_ms)}</td>
        <td>{row.completed}/{row.trials}</td><td>{row.justified}/{row.acted}</td><td>{row.spurious_handovers}</td><td>{row.duplicate_updates_applied}</td>
      </tr>)}</tbody></table></div>
      <label>Interruption <select value={selected} onChange={event => setScenario(event.target.value)}>
        {options.map(row => <option key={key(row)} value={key(row)}>Seed {row.seed} · {row.fault} · {row.training_ms} ms of training left</option>)}
      </select></label>
      {observation && <p>At decision time · {observation.witness_replies}/3 witness replies ·
        {' '}{Number(observation.link_probability * 100).toFixed(1)}% link ·
        {' '}{Number(observation.crash_probability * 100).toFixed(1)}% crash ·
        {' '}entropy {Number(observation.entropy).toFixed(2)}</p>}
      <ul>{sample.filter(row => key(row) === selected).map(row => <li key={row.policy}>
        {names[row.policy]} · {row.decision.replaceAll('_', ' ')} · witness deadline {time(row.witness_wait_ms)}
        {row.fallback_reason && ` · ${row.fallback_reason.replaceAll('_', ' ')}`}
        {' · '}model {time(row.completion_ms)} · {row.spurious_handovers} unnecessary handovers · {row.duplicate_updates_applied} duplicates applied
      </li>)}</ul>
    </>}
  </section>
}
