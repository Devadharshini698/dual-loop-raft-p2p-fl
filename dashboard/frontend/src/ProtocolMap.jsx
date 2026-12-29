import { useId } from 'react'
import { BookOpen, Database, FolderLock, Flower2, Inbox, Waypoints } from 'lucide-react'

const colors={idle:'#415875',flow:'#53dfbd',route:'#42d9f2',vote:'#b295ff',failed:'#f17b86',control:'#8bb5ff'}

function Block({ x,y,h=70,Icon,label,note,tone,children }) {
  return <g transform={`translate(${x} ${y})`} style={{'--edge':colors[tone||'idle']}}>
    <rect width="198" height={h} rx="10" fill={tone?'#142d3d':'#101e31'} stroke={colors[tone||'idle']} strokeWidth={tone?2:1}/>
    {Icon && <Icon x={12} y={14} width={19} height={19} stroke={tone?colors[tone]:'#9ab2cd'}/>}
    <text x={Icon?39:99} y={27} textAnchor={Icon?'start':'middle'} className="block-title">{label}</text>
    {children}
    <text x={99} y={h-14} textAnchor="middle" fill={tone?colors[tone]:'#b5c6db'}>{note}</text>
  </g>
}

function People({voters=false,f}) {
  return [1,2,3,4,5].map(n=>{
    const active = voters ? f.authorized.length && n<=3 : true
    const dim = !voters && f.mode==='stop' && n===1 && f.stage>=3
    const color = dim ? colors.failed : !active ? '#9fb5cf' : voters ? colors.vote : colors.flow
    return <g key={n} transform={`translate(${29+35*(n-1)} 49)`}>
      <circle r="14" fill="#0c1729" stroke={color}/>
      <text textAnchor="middle" y={4.5} fill={color} fontWeight="600">{voters?'V':'C'}{n}</text>
    </g>
  })
}

export default function ProtocolMap({ f }) {
  const id=useId().replaceAll(':','')
  const {stage:s, mode:m, stopped, published, authorized} = f
  const relayed=m!=='normal'
  const after=s>=3
  const blocked=after && m==='stop'
  const direct=after && (m==='relay'||m==='stop') ? 'failed' : after ? 'flow' : 'idle'
  const via=after && relayed ? (blocked?'failed':'route') : 'idle'
  const receipt=s===9
  function line(path,tone='idle',moving=false) {
    return <path d={path} stroke={colors[tone]} fill="none" strokeWidth={tone==='idle'?1.6:2.5}
      markerEnd={`url(#${id}${tone})`} className={tone==='failed'?'blocked-path':moving&&tone!=='idle'?'flow-motion':''}/>
  }
  return <svg className="protocol-map" viewBox="0 0 740 350" role="img" aria-label={`Illustrative contribution flow. ${f.title}. ${f.text}`}>
    <defs>{Object.entries(colors).map(([k,color])=>
      <marker id={id+k} key={k} viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">
        <path d="M0 0L10 5L0 10Z" fill={color}/></marker>)}</defs>
    {line('M110 95V52H270',via,s===3)}
    <text x="139" y="40" fill={via==='idle'?'#98aec9':colors[via]}>TCP · N2 relay</text>
    {line('M370 83V135',blocked?'idle':via,s===3)}
    <text x="239" y="129" textAnchor="middle" fill="#72dce2">TCP</text>
    <text x="379" y="113" fill="#72dce2">TCP</text>
    <text x="620" y="123" textAnchor="end" fill="#c8b6ff">Local inbox</text>
    {line('M210 158H270',direct,s===3)}
    {direct==='failed' && <>
      <text x="236" y="148" fill={colors.failed} textAnchor="middle">C1</text>
      <text x="239" y="180" fill={colors.flow} textAnchor="middle">C2–5</text>
      {line('M210 190H270','flow',s===3)}
    </>}
    <text x="499" y="151" textAnchor="middle" fill="#abc2db">Local</text>
    {line('M468 163H530',s>=4?'flow':'idle',s===4)}
    {line('M176 195V224H641V200',after?'control':'idle',s===3 || s===4)}
    <rect x="282" y="211" width="192" height="25" rx="5" fill="#0b1627"/>
    <text x="378" y="228" fill="#a9caff" textAnchor="middle">gRPC · Flower control</text>
    {line('M87 195V267',s>=2?'flow':'idle',s===2)}
    {line('M562 200V215H501V300H469',s>=6?'flow':'idle',s===6)}
    {line('M628 135V103',s>=7?'vote':'idle',s===7)}
    {line('M685 200V267',published?'flow':'idle',s===8)}
    {line('M185 267V254H291V201',receipt?'route':'idle',receipt)}
    {line('M277 201V244H155V267',receipt?'flow':'idle',receipt)}
    {receipt && line('M530 318H491V264H460V201','route',true)}
    <Block x={12} y={95} h={100} label="FL clients" tone={blocked?'failed':s<=4?'flow':null}
      note={blocked?'C1 cannot deliver':s===1?'Local training':s===2?'Five updates saved':'5 client identities'}>
      <People f={f}/>
    </Block>
    <Block x={270} y={15} h={68} Icon={Waypoints} label="One-hop relay" tone={via==='idle'?null:via}
      note={!after?'Optional N2 route':blocked?'Route unavailable':relayed?'Same C1 payload':'Unused'}/>
    <Block x={530} y={4} h={99} label="Raft voters · UDP" tone={s>=7?'vote':null} note={authorized.length?'3 of 5 commit manifest':'Manifest only'}>
      <People f={f} voters/>
    </Block>
    <Block x={270} y={135} h={66} Icon={Inbox} label="Collector" tone={blocked?'failed':receipt?'route':after&&s<=5?'flow':null}
      note={receipt?'Look up receipt':!after?'Direct or relayed':s===4?'Match control tokens':f.arrivals.length+' payload arrivals'}/>
    <Block x={530} y={135} h={65} Icon={Flower2} label="Flower ServerApp" tone={stopped?'failed':s>=4?'flow':'control'}
      note={stopped?'Selection blocked':s>=8?'Published':s===7?'Check commitment':s===6?'Compute FedAvg':s===5?'Five selected':s===4?'Check identities':'Coordinate training'}/>
    <Block x={12} y={268} Icon={BookOpen} label="Local journals" tone={s>=2?'flow':null} note={f.journal}/>
    <Block x={270} y={268} Icon={FolderLock} label="Local staging" tone={s>=6?'flow':null} note={s>=6?'Tensors + manifest':'Waiting for selection'}/>
    <Block x={530} y={268} Icon={Database} label="SQLite checkpoint" tone={published?'flow':null} note={published?'Model + completion':stopped?'Previous model kept':'No new checkpoint'}/>
  </svg>
}
