export const fmt = n => n == null ? 'N/A' : n.toLocaleString('en-US')
export const pretty = s => s?.replaceAll('_',' ') ?? 'N/A'
export const cases = {
  'MR3-N2':'Timeout, then inclusion', 'MR4-N2':'Delivery, then safe stop',
  C3:'Client exit after forwarding', C9:'Server exit before publication',
  C10:'Server exit after publication', C12:'Leader exit after commitment',
  D10:'Previous-round replay', C4:'Relay exit before forwarding',
}
export function code(t) {
  if (t.id.startsWith('R/')) return t.id.split('-')[1]
  return t.id.slice(2)
}
export const reassessed = t => t.assessed !== t.original_state
export const progress = t => t.completed*100/t.target
export const description = t => {
  if (t.assessed==='timeout') return 'Run timeout'
  if (t.assessed==='expected_safe_noncompletion') return 'Expected safe stop'
  if (t.assessed==='unexpected_safe_noncompletion') return 'Unexpected safe stop'
  if (t.full) return 'Completed'
  return pretty(t.assessed).replace('safe noncompletion','Safe stop')
}
export const filters = {
  'All outcomes':()=>true, Completed:t=>t.full, Incomplete:t=>!t.full,
  'Expected safe stop':t=>t.assessed==='expected_safe_noncompletion',
  'Unexpected safe stop':t=>t.assessed==='unexpected_safe_noncompletion',
  'All safe stops':t=>t.assessed.includes('safe_noncompletion'),
  'Run timeout':t=>t.assessed==='timeout',
  'Provisional timeout':t=>t.assessed.includes('provisional_timeout'),
  'Reassessed':reassessed,
}
export const emptyFilters = {query:'',cohort:'',seed:'',mode:'',outcome:'All outcomes'}
export function selectTrials(rows, criteria, sort) {
  const {query,cohort,seed,mode,outcome}=criteria
  const subset=rows.filter(t=>(!cohort||t.id[0]===cohort) && (!mode||t.mode===mode) &&
    (!seed||String(t.seed)===seed) && filters[outcome](t) &&
    t.id.toLowerCase().includes(query.trim().toLowerCase()))
  const key=t=>sort.key==='progress'?progress(t):sort.key==='outcome'?description(t):t[sort.key]
  return subset.sort((a,b)=>{
    const x=key(a),y=key(b)
    if (x==null || y==null) return Number(x==null)-Number(y==null)
    const order=typeof x==='number'?x-y:String(x).localeCompare(String(y),'en',{numeric:true})
    return (sort.desc?-1:1)*order
  })
}
export function exportCSV(rows) {
  if(!rows.length) return ''
  const header=Object.keys(rows[0])
  const quote=v=>'"'+String(v??'').replaceAll('"','""')+'"'
  return [header.join(','), ...rows.map(t=>header.map(k=>quote(t[k])).join(','))].join('\r\n')
}
export function move(trace,index,action) {
  const last=trace.events.length-1
  return {first:0, back:Math.max(0,index-1), next:Math.min(last,index+1),
    fault:trace.failure, end:last}[action]
}
