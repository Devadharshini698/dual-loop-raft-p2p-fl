import assert from 'node:assert/strict'
import {selectTrials, emptyFilters, exportCSV, move, code} from '../frontend/src/formal.js'

const load=async path=>{
  const r=await fetch('http://127.0.0.1:'+(process.env.DASHBOARD_PORT || '8512')+'/api/'+path)
  assert.equal(r.status,200)
  return r.json()
}
const {trials}=await load('formal-records')
const {cases}=await load('formal-traces')
const query=(partial,key='id',desc=false)=>selectTrials(trials,{...emptyFilters,...partial},{key,desc})
assert.equal(query({}).length,70)
assert.deepEqual(query({query:'c9',seed:'45',mode:'N2'}).map(t=>t.id),['R/45-C9-N2'])
assert.equal(query({cohort:'M',mode:'N1'}).length,8)
for(const [outcome,n] of Object.entries({Completed:60,Incomplete:10,Reassessed:3,
    'Expected safe stop':1,'Unexpected safe stop':1,'Run timeout':1,'Provisional timeout':1,'All safe stops':9})){
  assert.equal(query({outcome}).length,n,outcome)
}
assert.equal(query({},'frame_bytes',true).at(-1).frame_bytes,null)
assert.equal(query({},'progress')[0].id,'M/MR5-N1')
assert.equal(query({cohort:'X',query:'X/D'},'id')[1].id,'X/D2')
assert.equal(exportCSV(query({outcome:'Incomplete'})).split('\n').length,11)
assert.equal(exportCSV([]),'')
assert.equal(Object.keys(cases).length,20)
for(const [id,trace] of Object.entries(cases)){
  const trial=trials.find(t=>t.id===id)
  assert.ok(code(trial))
  assert.equal(move(trace,0,'back'),0)
  assert.equal(move(trace,0,'fault'),trace.failure)
  const end=move(trace,0,'end')
  assert.equal(move(trace,end,'first'),0)
  assert.equal(move(trace,end,'next'),end)
  assert.equal(move(trace,end,'back'),end-1)
  for(let i=0;i<end;i++) assert.equal(move(trace,i,'next'),i+1)
}
console.log('70 trial records, all outcome filters, CSV, sorting and 20 replay navigation sequences passed')
