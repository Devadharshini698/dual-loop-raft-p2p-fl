import { useEffect, useState } from 'react'

export default function LoopbackEvidence() {
  const [run, setRun] = useState(null)
  useEffect(() => {
    const controller = new AbortController()
    const refresh = async () => {
      try {
        const response = await fetch('/api/loopback-evidence', {signal: controller.signal})
        if (response.ok) setRun(await response.json())
      } catch {
        if (!controller.signal.aborted) setRun(null)
      }
    }
    refresh()
    const timer = setInterval(refresh, 5000)
    return () => { clearInterval(timer); controller.abort() }
  }, [])
  if (!run) return null
  return <section className="col-span-12 min-w-0 break-words rounded-xl border border-slate-700 p-5 text-sm space-y-3">
    <h2 className="text-lg font-semibold">Local Raft and Flower · {run.run}</h2>
    <p>{run.source} → {run.target} · {run.duration_ms} ms directed outage · {run.drops} UDP sends blocked</p>
    <p>Last reported peer states</p>
    {Object.entries(run.peers).map(([id, peer]) =>
      <p key={id}>{id} · {peer.role} · term {peer.term} · commit {peer.commit_index} · {peer.utc}</p>)}
    <p>Witness replies ({run.count})</p>
    {run.replies.map((reply, i) => <p key={i}>{reply.node_id} heard {reply.witness_id} report
      {' '}{reply.target} {reply.alive ? 'recently heard' : 'not recently heard'} · {reply.utc}</p>)}
    <p>{run.matched == null ? 'Awaiting comparison' : run.matched ? 'Journal and model match reference' : 'Reference mismatch'}</p>
    {run.rounds.map(r => <p key={r.round} className="break-all">Round {r.round} · {r.accepted} contributions · {r.digest}</p>)}
    {run.comparisons?.length > 0 && <details open>
      <summary>{run.historical ? "Historical" : "Saved"} matched local experiments</summary>
      {run.comparisons.map(row => <p key={row.run}>
        {row.case} · {row.mode} · {row.duration_ms} ms · {row.run} · {row.verified
          ? `${row.drops} blocked sends · ${(row.accuracy*100).toFixed(2)}% ${row.accuracy_split === 'test' ? 'test' : 'historical training-shard'} accuracy · exact recovery`
          : 'Verification failed'}
      </p>)}
    </details>}
  </section>
}
