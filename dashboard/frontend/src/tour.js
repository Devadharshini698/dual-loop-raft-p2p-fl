export const guide = [
  ['overview','Research problem and overview','A client can lose a reply even when its update reaches the model. Compare durable progress across the same eight schedules, then ask how we prove inclusion.'],
  ['recovery','System architecture','Follow the TCP payload and Flower gRPC control paths. A local inbox passes the manifest to Raft. Only the voters use UDP to replicate it.', 'normal',1],
  ['simulation','Asymmetric link failure','Select Probe and Local terms. Node 4 reports earlier contact to Node 1. Select Step-down to see the T7 leader receive the T8 request on the standard side.', 'ambiguous'],
  ['simulation','Leader crash and recovery','Select RequestVote, Majority and Rejoined. Two peer grants plus the self-vote elect Node 2. Restarting Node 1 does not restore leadership.', 'leader'],
  ['recovery','Contribution recovery','One relay forwards the original update when direct delivery fails. Follow its unchanged identity to the checkpoint and receipt.', 'relay',3],
  ['recovery','Duplicate prevention','The collector sees the same update twice after a lost reply. Advance one stage and check why six deliveries yield five contributions.', 'duplicate',3],
  ['failures','MR3 · Timeout and successful inclusion','The client timed out, yet the authorized membership included its contribution. Inspect the checkpoint and receipt before deciding the outcome.', 'MR3-N2'],
  ['failures','MR4 · Delivery and safe stop','The payload arrived, but the last round stopped before publication. Inspect client leadership reports and compare nine checkpoints with ten scheduled rounds.', 'MR4-N2'],
  ['results','Verified experimental results','Inspect the logical checkpoints and their reference comparisons. Use the explorer to show unsuccessful cases and distinguish membership from acknowledgement.', 'Model integrity'],
  ['overview','Research conclusion and limitations','The relay-enabled policy completed more rounds with a larger retry budget and more traffic. These observations depend on surviving storage and explicit resubmission.'],
]
export function shortcut(e) {
  if(e.defaultPrevented || e.isComposing || e.altKey || e.ctrlKey || e.metaKey ||
    e.target?.closest?.('input, textarea, select, [contenteditable], [role="textbox"], [role="slider"], dialog, [role="dialog"]')) return
  if(e.key==='Escape')return 'exit'
  if(e.key==='ArrowLeft')return -1
  if(e.key==='ArrowRight')return 1
  if((e.code==='Space'||e.key===' ') && !e.repeat && !e.target?.closest?.('a,summary'))return 'toggle'
}
