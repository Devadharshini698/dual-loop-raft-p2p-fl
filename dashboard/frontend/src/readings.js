export const threshold=0.60
export function alarmView(alarm){
  if(!alarm)return {status:'Awaiting first tick',score:'—',gate:'No observation'}
  return {
    score:alarm.raw_score.toFixed(3),
    gate:alarm.raw_score>=threshold?'Score threshold met':'Below score threshold',
    status:alarm.active?'Alarm active':'No alarm',
  }
}
export function advice(s){
  if(!s.tick)return 'No recommendation yet'
  if(s.scenario==='ambiguous' && s.tick>=8 && s.tick<14)
    return 'Scripted advice · '+s.dual_loop.planner_and_fl.recommended_timeout_ms+' ms timeout'
  if(s.scenario==='leader' && s.tick>=4 && s.tick<7 && s.dual_loop.planner_and_fl.provisional_leader_enabled)
    return 'Scripted advice · Provisional buffering'
  return 'No new advisory action shown'
}
export const probabilities = [
  ['link','Link failure','#ffc179'],['crash','Crash','#ff8193'],
  ['healthy','Healthy-slow','#4de0a5'],['unresolved','Unresolved','#b2bcd0'],
]
