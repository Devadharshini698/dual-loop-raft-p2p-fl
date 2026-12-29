import { Signals, Loops, Studies } from './Telemetry'
import { advice, alarmView, probabilities, threshold } from './readings'
import { Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis, CartesianGrid } from 'recharts'

function Outputs({state:s}){
  const a=alarmView(s.live_alarm)
  return <div className="model-readings">
    <section className="alarm-box">
      <div className="sensor-heading"><h3>Demo crash detector</h3><strong className={s.live_alarm?.active?'hot':''}>{a.status}</strong></div>
      <dl><div><dt>Component score</dt><dd>{a.score}</dd></div>
        <div><dt>Threshold</dt><dd>{threshold.toFixed(2)}</dd></div>
        <div><dt>Score check</dt><dd>{a.gate}</dd></div></dl>
      <p>Node 3 features → local neural classifier → uncalibrated crash score. A score below the threshold cannot trigger the score rule. The combined alarm also checks contact and silence.</p>
    </section>
    <section className="preset-box">
      <h3>Scripted scenario probabilities</h3>
      <div className="preset-bars">{probabilities.map(([k,label,color])=>{
        const percent=Math.round(s.probabilities[k]*100)+'%'
        return <div key={k}><span>{label}</span><strong style={{color}}>{percent}</strong>
          <div><i style={{width:percent,background:color}}/></div></div>
      })}</div>
      <p>The scenario sets these four values, including an unresolved state. They are independent of the detector score and are not native measurements.</p>
    </section>
    <p className="distinction">The score is not a calibrated probability. Comparing it directly with the scripted crash percentage would be misleading.</p>
  </div>
}

function Drift({state:s}){
  const shift=s.scenario==='drift'
  const lines=[['drift','Drift score','#ba9aff'],['error','Prediction error','#ff7c91'],['accuracy','Synthetic accuracy','#50e6b1']]
  const axis={tick:{fill:'#c0d0e4',fontSize:13},tickLine:false,axisLine:false}
  return <section className="drift-plot" id="drift-view">
    <div className="sensor-heading"><h3>Drift and response</h3>
      <span>{shift?'Shift samples · '+s.recovery_sample:'No drift preset selected'}</span></div>
    <div className="series-key">{lines.map(([k,label,color])=><span key={k}><i style={{background:color}}/>{label}</span>)}</div>
    <div className="chart-slot">{s.timeline.length?<ResponsiveContainer width="100%" height="100%">
      <LineChart data={s.timeline} margin={{top:12,right:24,left:10,bottom:12}}>
        <CartesianGrid vertical={false} stroke="#243b54"/>
        <XAxis {...axis} dataKey="tick" type="number" domain={[0,Math.max(10,s.tick)]} allowDecimals={false}
          label={{value:'Simulation tick',position:'insideBottom',offset:-9,fill:'#c0d0e4'}}/>
        <YAxis {...axis} width={56} domain={[0,1]} label={{value:'Value',angle:-90,position:'insideLeft',fill:'#c0d0e4'}}/>
        <Tooltip labelFormatter={v=>'Tick '+v} formatter={v=>Number(v).toFixed(3)}
          contentStyle={{background:'#0b1728',border:'1px solid #53718e',borderRadius:9,fontSize:14}}/>
        {shift && s.tick>=5 && <ReferenceLine x={5} stroke="#ffc179" strokeDasharray="5 4" label={{value:'Shift · 5',fill:'#ffc179',position:'insideTopRight'}}/>}
        {lines.map(([k,label,color])=><Line key={k} type="linear" name={label} dataKey={k} stroke={color}
          strokeWidth={2.6} dot={s.tick===1} isAnimationActive={false}/>)}
      </LineChart>
    </ResponsiveContainer>:<p>Press Play or +1 tick to see the first component output.</p>}</div>
    <p>Drift is the detector’s response to changing inputs. Error is 1 minus the probability assigned to the scripted label before the local update. Only the drift preset supplies accuracy from tick 5 onward, using 30 synthetic checks per tick. These checks do not measure held-out performance.</p>
  </section>
}

export default function BrainMonitor({state,choose}){
  return <><section className="panel col-span-12 instruments">
    <div className="sensor-heading"><h2>Live illustrative telemetry · Node 3</h2><span>{advice(state)}</span></div>
    <nav className="signal-nav" aria-label="Telemetry sections">
      <span>Demo encoder v{state.encoder_version}</span>
      <button onClick={()=>document.getElementById('drift-view').scrollIntoView()}>Drift and safety ↓</button>
      <button onClick={()=>document.getElementById('saved-view').scrollIntoView()}>Saved simulator studies ↓</button>
    </nav>
    <div className="reading-grid"><Signals state={state}/><Outputs state={state}/></div>
    <Drift state={state}/><Loops state={state} choose={choose}/>
  </section><div className="col-span-12" id="saved-view"><Studies/></div></>
}

export function PanelTitle({ kicker, title, aside }) {
  return <div className="mb-5 flex items-start justify-between gap-4">
    <div><p className="section-label">{kicker}</p><h2 className="mt-1 text-lg font-semibold tracking-tight text-white">{title}</h2></div>
    {aside && <span className="tag">{aside}</span>}
  </div>
}
