// Illustrative walkthrough state only. No sockets, training, storage or trial execution.
export const modes = {
  normal: 'Normal delivery', relay: 'Relay recovery', duplicate: 'Duplicate delivery', stop: 'Safe noncompletion',
}
export const stages = [
  ['Local training','Train','Five clients train locally from the same starting model. Each prepares one update.',
    'The Flower ServerApp coordinates the round. Each client reports a local term and leader observation. These reports are context for the application, never election votes.'],
  ['Identity and journal','Journal','Each client saves its update as pending before it tries to send it.',
    'A logical key identifies the training operation. A second digest binds the exact payload and sample count. Neither includes the route.'],
  ['Payload delivery','Deliver','Five clients send their updates directly. Flower carries the control responses separately.',
    'N1 has one direct attempt per fit call. In N2, a transport error permits one extra attempt through one relay. A transport reply alone does not establish inclusion.'],
  ['Validation','Validate','The collector matches each payload to its control metadata. The server checks the round and starting model.',
    'Match the session, logical round, client, starting model, sample count, identity and digest. Collapse compatible copies. Conflicting content must stop acceptance.'],
  ['Membership selection','Select','All five clients are eligible. At least three reports agree on one leader in the highest observed term.',
    'Only distinct, unambiguous voter reports count. Reject term regression and conflicting leadership. Selection permits staging but cannot authorize publication.'],
  ['Staging and aggregation','Stage','The server saves the selected tensors locally with the ordered manifest, then computes the weighted average.',
    'A surviving stage takes precedence on restart. A hash cannot replace missing tensors. The server cannot reconstruct an unavailable committed payload.'],
  ['Raft authorization','Authorize','Three of five voters commit the ordered membership manifest. The application checks persisted commitment separately.',
    'A matching readable committed prefix can establish authority if no readable record conflicts. Raft replicates the manifest only. Model tensors remain on local disk.'],
  ['Durable publication','Publish','One SQLite transaction saves the model checkpoint and server completion record. Client journals are still pending.',
    'The authorized set contributes once per logical round. Recomputing a stored aggregate for restart validation does not publish it again.'],
  ['Receipt reconciliation','Reconcile','A later eligible callback queries the collector. Each matching receipt moves that client’s pending entry to committed.',
    'The lookup matches the original identity and digest against the durable completion record. Without a later callback a client may remain uncertain.'],
]
const stories = {
  relay: {
    3:'Client 1’s direct send fails. One relay forwards the original update with its identity, sample count and payload unchanged.',
    4:'The forwarded update matches Client 1’s control response. All five updates are distinct.',
    9:'The relayed update is included once. Later receipt checks confirm all five client updates in one checkpoint.',
  },
  duplicate: {
    3:'Client 1’s direct send reaches the collector but its reply is lost. The relay delivers the same update again. Six payloads arrive.',
    4:'Two copies of Client 1 have the same key and content. One copy counts. Five distinct contributions remain.',
    6:'Only five updates enter FedAvg. The second copy gives Client 1 no additional weight.',
    9:'Six arrivals led to five authorized members and one checkpoint. Client 1’s weight stayed at 20%.',
  },
  stop: {
    3:'Client 1 cannot reach the collector directly or through the relay. Only four payloads arrive.',
    4:'Four updates match the round. The required contribution from Client 1 is missing.',
    5:'Four of five clients are eligible. Selection stops. The previous checkpoint remains intact and all five client records stay pending.',
  },
}
export const limit = mode => mode === 'stop' ? 5 : 9
const flags = ['Trained locally','Pending','Delivered','Validated','Selected','Staged','Authorized','Published','Reconciled']
const routes = { normal:'Direct', relay:'Direct failed → one hop', duplicate:'Direct + one hop', stop:'Both paths unavailable' }

export function frame(mode, stage) {
  const end=limit(mode)
  if (!(mode in modes) || !Number.isInteger(stage) || stage<1 || stage>end) throw Error('Invalid illustration step')
  const keys = ['k₁','k₂','k₃','k₄','k₅']
  const arrivals = stage<3 ? [] : mode==='stop' ? keys.slice(1) : mode==='duplicate' ? [...keys,keys[0]] : keys
  const unique = stage<4 ? [] : [...new Set(arrivals)]
  const selected = stage>=5 && unique.length===keys.length
  const authorized = selected && stage>=7 ? unique : []
  const published = authorized.length===keys.length && stage>=8
  const stopped = stage===5 && !selected
  const [title,,text,detail] = stages[stage-1]
  return {
    mode,stage,title,detail,end,stopped,published,arrivals,unique,selected,authorized,
    text:stories[mode]?.[stage] || text,
    flag: stopped ? 'Safely stopped' : stage===3 && mode==='stop' ? 'Path unavailable' :
      stage===4 && mode==='duplicate' ? 'Duplicate removed' : flags[stage-1],
    route:stage<3?'Not sent':routes[mode],
    journal:stage<2?'Not written':stage===9?'Committed':'Pending',
    membership:stopped?'Rejected set':authorized.length?'Authorized':selected?'Selected':'Not selected',
    checkpoint:published?'Published once':stopped?'Previous retained':'Unchanged',
    identity:stage>=2 ? keys[0] : null,
  }
}
