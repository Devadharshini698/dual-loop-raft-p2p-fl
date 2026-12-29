import { useEffect, useState } from 'react'
import { Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { PanelTitle } from './BrainMonitor'
import './matched.css'

const tabs = ['Classifier', 'Fault detection', 'New and restarted peers', 'FL continuity', 'Overhead', 'Rare crashes', 'Long partitions']
const number = value => value == null ? '—' : Number(value.toFixed(2))
const pct = value => value == null ? '—' : number(value * 100) + '%'
const ci = values => values?.[1] == null ? number(values?.[0]) : values ? `${number(values[0])} [${number(values[1])}, ${number(values[2])}]` : '—'

function Grid({columns, rows}) {
  return <div className="study-scroll"><table><thead><tr>{columns.map(c => <th key={c}>{c}</th>)}</tr></thead>
    <tbody>{rows.map((r,i) => <tr key={i}>{r.map((v,j) => <td key={j}>{v}</td>)}</tr>)}</tbody></table></div>
}

function Classifier({data}) {
  const [key,setKey] = useState('heldout')
  const rows = data[key]
  const effects = data[key+'_effects']
  return <>
    <label>Paired scenarios <select value={key} onChange={e=>setKey(e.target.value)}>
      <option value="heldout">Held-out seeds {data.seeds[0]}–{data.seeds.at(-1)}</option>
      <option value="previous">Earlier cohort ({data.previous[0].trials / 4} seeds)</option>
    </select></label>
    <Grid columns={['Policy','Completed','Correct link actions','Correct crash actions','Fallbacks','Coverage','Election starts on links','Handovers on links','Duplicates']}
      rows={rows.map(r=>[r.name,r.completed+'/'+r.trials,...r.caught.map((v,i)=>v+'/'+r.classes[i].support),r.trials-r.acted,pct(r.acted/r.trials),r.attempts,r.handovers,r.duplicates])}/>
    <p>Mean completion change in ms, recheck minus original {ci(effects.completion_ms)}. Complete seed pairs {effects.completion_ms_pairs ?? "unreported"}. Original uses one training vector per trace and recheck uses two. Threshold 0.60. Brackets show a 95% interval when available.</p>
    <h3>Predictions before the action threshold</h3>
    <Grid columns={['Policy','Actual class','Precision','Recall','F1','Predicted link','Predicted crash','Predicted slow']}
      rows={rows.flatMap(r=>r.classes.map((c,i)=>[r.name,i?'Crash':'Link',pct(c.precision),pct(c.recall),pct(c.f1),...r.matrix[i]]))}/>
    <p>The last three columns form the confusion matrix. Binary macro-F1: {rows.map(r=>r.name+' '+pct(r.macro_f1)).join(' · ')}. Each seed has two training stages per fault.</p>
    <h3>Stable network · resolved heartbeat gaps</h3>
    <Grid columns={['Classifier','Link F1','Crash F1','Healthy / slow F1','Macro-F1','Scored gaps']}
      rows={Object.entries(data.stable || {}).map(([name,r])=>[name,pct(r.classes[0].f1),pct(r.classes[1].f1),pct(r.classes[2]?.f1),pct(r.macro_f1),r.classes.reduce((n,c)=>n+c.support,0)])}/>
    <p>Resolved gaps from simulated messages. The oracle reference uses injected training labels. The other models train on protocol labels. Older binary results omit the healthy / slow class.</p>
  </>
}

function Detection({data}) {
  const [key,setKey] = useState('restart')
  const [guarded,setGuarded] = useState(false)
  const item = (guarded && data.guarded ? data.guarded : data.faults)[key]
  return <>
    <label>Fault schedule <select value={key} onChange={e=>setKey(e.target.value)}>{Object.keys(data.faults).map(name=><option key={name}>{name}</option>)}</select></label>
    {data.guarded && <><label>Training labels <select value={String(guarded)} onChange={e=>setGuarded(e.target.value==='true')}>
      <option value="false">Original · 2 seconds</option><option value="true">Confirmation required · 3 seconds</option>
    </select></label>
    <p>Confirmation mode waits for evidence of a restart. Permanent silence leaves the training label unresolved. Detection continues independently.</p></>}
    <p>{item.resolved} of {item.episodes} suspicions resolved · coverage {item.episodes?pct(item.resolved/item.episodes):'—'} · label error {item.resolved?pct(item.errors/item.resolved):'—'} · mean resolution {number(item.resolution_ms)} ms · {item.pending} pending</p>
    <Grid columns={['Detector','Recovered','Samples [95% CI]','Recovery ms','Detection ms','Missed crashes','Mistakes / healthy h','Duration ms','Recurrence ms','Censored mistakes']}
      rows={Object.entries(item.methods).map(([name,r])=>[name,r.recovered+'/'+data.seeds.length,ci(r.recovery),number(r.recovery ? r.recovery[0]*100 : null),number(r.detection_ms),r.misses,number(r.rate),number(r.mistake_duration_ms),number(r.recurrence_ms),r.censored])}/>
    <p>All detectors see the same messages. Recovery starts when 20-sample accuracy reaches 85% and stays there through the end. Each sample spans 100 ms. Times average observed events. A dash means no estimate.</p>
  </>
}

function Continuity({data}) {
  const [task,setTask] = useState('synthetic')
  const [period,setPeriod] = useState('250')
  const group = data[task][period]
  const points = Array.from({length:8},(_,i)=>Object.fromEntries([['round',i+1],...Object.entries(group).map(([name,r])=>[name,100*r.curve[i]])]))
  return <>
    <label>Workload <select value={task} onChange={e=>setTask(e.target.value)}><option value="synthetic">Synthetic</option>{data.images && <option value="images">CIFAR-10 subset</option>}</select></label>
    <label>Round deadline <select value={period} onChange={e=>setPeriod(e.target.value)}><option value="250">250 ms</option><option value="1000">1,000 ms</option></select></label>
    <Grid columns={['Policy','Expired rounds','Stall %','Availability',data.historical ? 'Historical final accuracy' : 'Final test accuracy','Reached 80%','Time to 80% (ms)']}
      rows={Object.entries(group).map(([name,r])=>[name,ci(r.lost),number(r.stall_percent[0]),pct(r.availability[0]),pct(r.final[0]),r.reached+'/'+data.seeds.length,number(r.target_ms?.[0])])}/>
    <h3>Mean {data.historical ? 'historical' : 'validation'} accuracy (%) across eight scheduled rounds</h3>
    <ResponsiveContainer width="100%" height={190}><LineChart data={points}><XAxis dataKey="round"/><YAxis domain={[0,100]}/><Tooltip contentStyle={{background:'#141d28'}}/>
      {Object.keys(group).map((name,i)=><Line key={name} dataKey={name} stroke={['#b599ff','#ffb568','#4de0a5'][i]} strokeWidth={2} isAnimationActive={false}/>)}</LineChart></ResponsiveContainer>
    <p>Purple: uninterrupted · orange: original · green: recheck. Four consecutive interruption delays are replayed against round deadlines. Availability is the share of scheduled time outside modeled stalls.</p>
  </>
}

function Rare({data}) {
  if (!data.rare) return <p>Run the rare crash study to populate this comparison.</p>
  const rows = Object.entries(data.rare)
  return <>
    <h3>Rare crashes · 5% synthetic training prevalence</h3>
    <Grid columns={['Method','Top choice','Mean recall [95% CI]','At ≥ 0.60','False crash calls']}
      rows={rows.map(([name,r])=>[name,r.rare_hits+'/'+r.rare_total,ci(r.recall),r.threshold_hits+'/'+r.rare_total,r.false_calls])}/>
    <h3>Permanent outages · confirmed training labels</h3>
    <Grid columns={['Method','Detected','Mean ms among hits','Label errors','False episodes (12 schedules)','False seconds (5 s stress, total)']}
      rows={rows.map(([name,r])=>[name,r.permanent+'/'+r.total,number(r.mean_ms),r.label_errors+'/'+r.resolved,r.mistakes,r.stress_false_ms/1000])}/>
    <p>After three seconds of continuous negative witness reports, the monitor flags unavailability. A long partition can trigger this alarm. It cannot start an election or create a crash label.</p>
    <h3>Separate Raft trials · 5% crashes during training</h3>
    <Grid columns={['Method','Crash actions','Link trials','Unnecessary election starts','Spurious handovers']}
      rows={rows.map(([name,r])=>[name,r.crash_actions+'/'+r.crash_trials,r.link_trials,r.elections,r.handovers])}/>
    <p>Both models saw the same examples. Enhanced adds local class averages to the classifier. Election totals count distinct candidate and term pairs during link drops.</p>
  </>
}

function Partitions({data}) {
  if (!data.partitions) return <p>Run the partition study to populate this comparison.</p>
  const total = data.partitions['Fresh total']
  const pair = (r,field,scale=1) => [r.before,r.after].map(x=>x[field]==null?'—':number(x[field]/scale)).join(' → ')
  return <>
    <h3>Previous monitor → alternate path check</h3>
    <p>{total.trials} paired simulations on seeds 72000–72029. The original five-second study is separate. Times include all false alarm samples. Delay averages include detected outages only.</p>
    <Grid columns={['Scenario','False episodes','False seconds','Detected outages','Misses','Mean delay (ms)','Extra messages']}
      rows={Object.entries(data.partitions).map(([name,r])=>[name,pair(r,'episodes'),pair(r,'false_ms',1000),pair(r,'hits'),pair(r,'misses'),pair(r,'delay'),r.messages])}/>
    <p>Mean change in false alarm time per trial in ms [95% interval by seed] {ci(total.delta_ms)}. Shared label errors {total.errors}/{total.resolved} resolved.</p>
    <p>A reply on a separate simulated path suppresses alerts for up to 300 ms. Full isolation can still look like a crash. The monitor has no election or training authority.</p>
  </>
}

export default function MatchedStudy() {
  const [data,setData] = useState(null)
  const [tab,setTab] = useState(tabs[0])
  useEffect(()=>{
    fetch('/api/matched-study').then(r=>r.json()).then(setData).catch(()=>setData({detail:'Study unavailable'}))
  },[])
  return <section className="panel col-span-12 matched">
    <PanelTitle kicker={data?.historical ? 'HISTORICAL SIMULATION' : 'MATCHED SIMULATION STUDY'} title="Does a second witness check improve recovery?" aside={data?.seeds && data.seeds.length+' seeds · '+data.backend}/>
    {!data?.seeds ? <p>{data?.detail || 'Loading study…'}</p> : <>
      <div className="tab-bar flex-wrap">{tabs.map(name=><button key={name} className={tab===name?'active':''} onClick={()=>setTab(name)}>{name}</button>)}</div>
      {tab===tabs[6] && <Partitions data={data}/>}
      {tab===tabs[5] && <Rare data={data}/>}
      {tab===tabs[0] && <Classifier data={data}/>}
      {tab===tabs[1] && <Detection data={data}/>}
      {tab===tabs[2] && <><Grid columns={['Training','Rare crash recall','New F1','After 15 labels','Restart F1','After 15 labels (restart)']}
        rows={Object.entries(data.transfer).map(([name,r])=>[name,...Object.values(r).map(ci)])}/>
        <p>Seed means with 95% bootstrap intervals when available. Five clients train on 100 examples each. A new model starts with a fresh head. Restart restores the previous head and available encoder. These trials use synthetic feature distributions.</p></>}
      {tab===tabs[3] && <Continuity data={data}/>}
      {tab===tabs[4] && <><Grid columns={['FL clients','Extra CPU %','Extra Python peak MB','Encoder / FL payload %']}
        rows={Object.entries(data.resources).map(([n,r])=>[n,ci(r.cpu),ci(r.memory),ci(r.traffic)])}/>
        <p>Paired process CPU, traced Python allocations and serialized JSON payloads over ten rounds with one exchange. Excludes network framing and Raft replication.</p></>}
    </>}
  </section>
}
