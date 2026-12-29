import assert from 'node:assert/strict'
import {guide,shortcut} from '../frontend/src/tour.js'
import {frame} from '../frontend/src/lifecycle.js'
assert.equal(guide.length,10)
assert.deepEqual(guide.filter(x=>x[0]==='simulation').map(x=>x[3]),['ambiguous','leader'])
assert.deepEqual(guide.filter(x=>x[0]==='failures').map(x=>x[3]),['MR3-N2','MR4-N2'])
for (const [page,title,note,preset,stage] of guide) {
  assert.ok(title&&note)
  if(page==='recovery')assert.equal(frame(preset,stage).stage,stage)
}
for(const [key,value] of [['ArrowLeft',-1],['ArrowRight',1],['Escape','exit'],[' ','toggle']]){
  assert.equal(shortcut({key}),value)
  assert.equal(shortcut({key,ctrlKey:true}),undefined)
  for(const type of ['input','select','textarea','[contenteditable]']){
    assert.equal(shortcut({key,target:{closest:s=>s.includes(type)}}),undefined)
  }
}
assert.equal(shortcut({code:'Space',repeat:true}),undefined)
console.log('Tour order, walkthrough states, shortcuts and editable controls passed')
