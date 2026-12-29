import assert from 'node:assert/strict'
import { frame, limit, modes } from '../frontend/src/lifecycle.js'

let frames = 0
for (const mode of Object.keys(modes)) {
  const stop = mode === 'stop'
  const end = limit(mode)
  const identity = frame('normal', 2).identity
  for (let stage = 1; stage <= end; stage++) {
    const f = frame(mode, stage)
    assert.equal(f.identity, stage < 2 ? null : identity)
    assert.equal(f.arrivals.length, stage < 3 ? 0 : stop ? 4 : mode === 'duplicate' ? 6 : 5)
    assert.equal(f.unique.length, stage < 4 ? 0 : stop ? 4 : 5)
    assert.equal(f.selected, !stop && stage >= 5)
    assert.equal(f.authorized.length, stage >= 7 ? 5 : 0)
    assert.equal(new Set(f.authorized).size, f.authorized.length)
    assert.equal(f.published, stage >= 8)
    assert.equal(f.journal, stage === 1 ? 'Not written' : stage < 9 ? 'Pending' : 'Committed')
    if (stage >= 3) assert.equal(f.arrivals.filter(k => k === identity).length, stop ? 0 : mode === 'duplicate' ? 2 : 1)
    if (stage >= 7) assert.equal(f.authorized.filter(k => k === identity).length, 1)
    frames++
  }
  assert.throws(() => frame(mode, end + 1))
  assert.equal(frame(mode, end).stopped, stop)
  assert.equal(frame(mode, end).checkpoint, stop ? 'Previous retained' : 'Published once')
}
assert.equal(frames, 32)
console.log('4 modes, 32 lifecycle frames passed')
