import { memo, useEffect, useState } from 'react'
import { Activity, ArrowUpRight, BookOpen, Boxes, ChartColumn,
  CircleCheck, Cpu, Flower2, GitBranch, LayoutDashboard, MonitorCheck, Network,
  PanelLeftClose, PanelLeftOpen, Pause, Play, Radio, RotateCcw, Route,
  TriangleAlert, Unplug, Workflow } from 'lucide-react'
import { usePresentation, Bar, Conclusion, PresentButton } from './Presentation'
import { Runtime } from './Telemetry'
import BrainMonitor from './BrainMonitor'
import ControlPanel from './ControlPanel'
import EvidencePanel from './EvidencePanel'
import FlowerRuntimeNotice from './FlowerRuntimeNotice'
import Ledger from './Ledger'
import Walkthrough from './Walkthrough'
import './recovery.css'
import VerificationPanel from './VerificationPanel'
import RecoveryComparison from './RecoveryComparison'
import Explorer from './Explorer'
import Replay from './Replay'
import { Banner } from './Archive'
import LoopbackEvidence from './LoopbackEvidence'
import Overview, { useEvidence, SourceButton } from './Overview'
import { useMissionControl } from './useMissionControl'

const sections = [
  ['overview', 'Research Overview', LayoutDashboard],
  ['simulation', 'Live Simulation', Network],
  ['recovery', 'Contribution Recovery', Route],
  ['failures', 'Failure Analysis', TriangleAlert],
  ['results', 'Experimental Results', ChartColumn],
  ['telemetry', 'AI & Telemetry', Cpu],
  ['diagnostics', 'System Diagnostics', MonitorCheck],
]
const current = () => sections.find(([id]) => '#'+id === location.hash) || sections[0]
const presets = [['ambiguous', 'Ambiguous silence'], ['drift', 'Sudden concept drift'], ['leader', 'Leader crash during FL']]

function Sidebar({ page, connected, flower, playing }) {
  const [small, setSmall] = useState(() => window.innerWidth < 1090)
  const toggle = small ? 'Expand navigation' : 'Collapse navigation'
  const status = connected ? (playing ? 'Playing' : 'Paused') : 'Reconnecting'
  const sdk = !connected ? 'Status unknown' : flower?.fallback ? 'Fallback shim' :
    flower?.available ? 'v'+flower.version : 'Unavailable'
  return <aside className={'rail'+(small ? ' compact' : '')}>
    <div className="wordmark"><Boxes size={31} strokeWidth={1.65}/><b>Observatory</b>
      <button onClick={() => setSmall(!small)} aria-expanded={!small} aria-label={toggle} title={toggle}>
        {small ? <PanelLeftOpen/> : <PanelLeftClose/>}
      </button>
    </div>
    <nav aria-label="Research sections">
      <div className="rail-label">Workspace</div>
      {sections.map(([id, label, Icon]) =>
        <a href={'#'+id} key={id} title={label} aria-label={label} aria-current={id === page ? 'page' : undefined}>
          <Icon size={19}/><span>{label}</span>
        </a>)}
    </nav>
    <div className="rail-end">
      <div className="rail-label">Simulation runtime</div>
      <div className="signal" title={'Simulation WebSocket · '+status}>
        <Radio size={18} className={connected ? 'ok' : 'warn'}/>
        <div>WebSocket<small>{connected ? 'Connected · '+status : status}</small></div>
        <i className={connected ? 'ok' : 'warn'}/>
      </div>
      <div className="signal" title={'Flower SDK · '+sdk}>
        <Flower2 size={18} className={!connected || !flower?.available || flower?.fallback ? 'warn' : 'ok'}/>
        <div>Flower SDK <small>{sdk}{connected && flower?.available && !flower?.fallback && ' · In-process'}</small></div>
      </div>
      <a className="repo" title="View published revision" aria-label="View published revision" href="https://github.com/Devadharshini698/dual-loop-raft-p2p-fl/tree/c145dc28340fb423028d78210137e98c27458565" target="_blank" rel="noreferrer">
        <GitBranch size={17}/><span>View repository</span><ArrowUpRight size={14} className="arrow"/>
      </a>
    </div>
  </aside>
}

function Stream({ page, mission, check, evidence }) {
  const { state, control, chooseScenario, verification, connected } = mission
  if (!state) return <><p className="panel">Connecting to the illustrative simulation…</p>{page==="diagnostics"&&<Runtime mission={mission} evidence={evidence}/>}</>
  if (page === 'simulation') return <>
    <ControlPanel mission={mission} check={check}/>
    <details className="archive-scope"><summary>Illustrative failure analysis · Protocol evidence and event ledger</summary>
      <div className="grid grid-cols-12 gap-4"><EvidencePanel state={state}/><Ledger state={state}/></div>
    </details>
  </>
  const diagnostics = page === 'diagnostics'
  return <>
    <div className="stream-strip">
      <div><Activity size={18}/><strong>{state.scenario_name}</strong><span>{state.virtual_ms.toLocaleString()} ms · Tick {state.tick} · Seed {state.seed}</span></div>
      <div><button data-playback="" onClick={() => control(state.playing ? 'pause' : 'play',state.speed)}>
        {state.playing ? <Pause size={15}/> : <Play size={15}/>}{state.playing ? 'Pause' : 'Play'}</button>
        <button onClick={() => control('step',1)}>+1 tick</button>
        <button onClick={() => control('reset')}><RotateCcw size={14}/>Reset</button></div>
    </div>
    <p className="notice">{!connected && 'Last received frame. '}Illustrative simulation · Scripted events and scenario probabilities. Live component readings are separate. Formal native Flower trials used no learned intervention.</p>
    <div className="grid grid-cols-12 gap-4">

      {page === 'telemetry' && <BrainMonitor state={state} choose={chooseScenario}/>}
      {diagnostics && <>
        <Runtime mission={mission} evidence={evidence}/>
        <div className="panel status-line col-span-12"><span>Safety floor <b>{state.metrics.safety_floor_ms} ms</b></span>
          <span>Model footprint <b>{state.model_footprint_bytes} B</b></span>
          <span>{state.flower_runtime?.message}</span>
          <button onClick={check}><CircleCheck size={16}/>Run all checks</button></div>
        <VerificationPanel state={state} verification={verification}/>
      </>}
    </div>
  </>
}

const Saved = memo(function Saved({ page, evidence, cue, conclusion }) {
  if (conclusion) return <Conclusion evidence={evidence}/>
  if (page === 'overview') return <Overview evidence={evidence}/>
  if (page === 'results') return <Explorer evidence={evidence} cue={cue}/>
  if (page === 'failures') return <Replay cue={cue}/>
  return <>
    <h3 className="break-title"><BookOpen size={18}/>Recorded evidence replay</h3>
    <p className="notice">Saved comparisons below are separate from the illustrative walkthrough and the formal 11.8B results.</p>
    <div className="grid grid-cols-12 gap-4"><RecoveryComparison/><LoopbackEvidence/></div>
  </>
})

export default function App() {
  const mission = useMissionControl()
  const evidence = useEvidence()
  const [[page,label,Icon], setPage] = useState(current)
  const { state, connected, error, runAllChecks } = mission
  useEffect(() => {
    const change = () => { setPage(current()); window.scrollTo(0, 0) }
    window.addEventListener('hashchange', change)
    return () => window.removeEventListener('hashchange', change)
  }, [])
  const tour=usePresentation(page,mission,target=>{
    history.replaceState(null,'','#'+target)
    setPage(current())
    window.scrollTo(0,0)
  })
  const archive = page === 'failures' || page === 'results'
  const research = page === 'overview' || archive
  const recovery = page === 'recovery'
  const check = () => { location.hash='diagnostics'; runAllChecks() }
  return <div className={tour.on?"workspace presenting":"workspace"}>
    <FlowerRuntimeNotice flower={state?.flower_runtime}/>
    <Sidebar page={page} connected={connected} flower={state?.flower_runtime} playing={state?.playing}/>
    <main className={"desk page-"+page}>
      <Bar tour={tour} label={label} page={page}/>
      <header className={page === "overview" ? "mast" : "mast small-mast"}>
        <div>
          <div className="mast-line"><h1>Application-Aware Fault Recovery</h1><span className="revision">Revision 11.8B</span></div>
          <h2>Raft-Coordinated Federated Learning</h2>
          {page === 'overview' && <p>Explore contribution delivery, consensus authorization, checkpoint recovery and model integrity under failures.</p>}
        </div>
        <div className="header-tools"><PresentButton tour={tour}/>{research ? <SourceButton evidence={evidence}/> : <span className={'mode '+(recovery ? 'replay' : 'demo')}>
          {recovery ? <Workflow size={16}/> : <Radio size={16}/>}{recovery ? 'ILLUSTRATIVE PROTOCOL WALKTHROUGH' : 'Illustrative simulation'}</span>}</div>
      </header>
      {page !== 'overview' && <h2 className="page-title"><Icon size={22}/>{label}{archive && <Banner/>}</h2>}
      {error && <p className="notice" role="alert"><Unplug size={17}/>Simulation command failed · {error}</p>}
      <Walkthrough active={recovery} cue={tour.cue}/>
      {research || recovery ? <Saved page={page} evidence={evidence} cue={tour.cue} conclusion={tour.on&&tour.step===9}/> : <Stream evidence={evidence} page={page} mission={mission} check={check}/>}
    </main>
  </div>
}
