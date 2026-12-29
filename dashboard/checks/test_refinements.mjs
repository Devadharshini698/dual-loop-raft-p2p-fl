import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {alarmView,threshold,probabilities} from '../frontend/src/readings.js'
import {guide} from '../frontend/src/tour.js'
const source=file=>readFileSync(new URL('../frontend/src/'+file,import.meta.url),'utf8')
const diagram=source('ProtocolMap.jsx')
for(const label of ['Local inbox','TCP','gRPC','Local staging','Local journals','SQLite checkpoint','Raft voters · UDP'])
  assert.ok(diagram.includes(label),label)
for(const term of ['four-byte','N0 returns parameters','committed state','outside the consensus log','later check receipts'])
  assert.ok(source('Walkthrough.jsx').includes(term))
assert.equal(threshold,.60)
assert.equal(alarmView(null).score,'—')
assert.equal(alarmView({raw_score:.38,active:false}).status,'No alarm')
assert.equal(alarmView({raw_score:.38,active:true}).status,'Alarm active')
assert.equal(alarmView({raw_score:.38,active:true}).gate,'Below score threshold')
assert.equal(alarmView({raw_score:.60,active:false}).gate,'Score threshold met')
assert.deepEqual(probabilities.map(([k])=>k),['link','crash','healthy','unresolved'])
assert.equal(guide.length,10)
for(const id of ['overview','simulation','recovery','failures','results','telemetry','diagnostics'])
  assert.ok(source('App.jsx').includes("['"+id+"',"))
assert.equal(source('Telemetry.jsx').split('export const signals=[')[1].split('export function Signals')[0].match(/^  \['/gm).length,10)
assert.ok(source('BrainMonitor.jsx').includes('ReferenceLine x={5}'))
console.log('Protocol labels, alarm separation, ten inputs, drift boundary and seven navigation entries passed')

const topology=source('Topology.jsx')
const baseEdge=topology.indexOf("selector: 'edge',")
assert.ok(baseEdge>=0)
for(const kind of ['request','grant','witness','reply','drop','fl'])
  assert.ok(topology.indexOf(`edge[kind="${kind}"]`)>baseEdge,kind+' must override default edge styling')
console.log('Cytoscape edge styling order passed')

assert.ok(source('ControlPanel.jsx').includes("'key-'+label"))
for(const role of ['Candidate','Follower','Rejoining','Offline','Suspected'])
  assert.ok((source('panels.css')+source('refinements.css')).includes('.key-'+role))
