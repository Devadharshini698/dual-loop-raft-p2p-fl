# 11.8B failure boundary audit

|Failure point|Existing behavior|Durable evidence|Loss|Duplicate risk|Authorization risk|Experiment|Change|
|---|---|---|---|---|---|---|---|
|Client fit or send|ClientApp constructs tensors and token|None before staging|Trained update|Retransmission|Control required|C1–3|Client journal|
|Relay|Forwards one copy|Logs|In-flight frame|Two routes|No authority|C4–5|Event markers|
|Collector|Maps control token to volatile tensors before receipts.deduplicate|None|Missing control or process|Direct and relay coalesce logically|Voter signatures checked|C6,D1–4|Replay exact original|
|Staging|ManifestCommit.stage freezes membership|SQLite staged_round|Local disk loss|Same set reused|No commitment yet|C7–8|Trace boundaries|
|Authorization|Leader proposes, ServerApp reads committed prefix|Raft state and inbox|Coordinator disk|Inherited proposals|Check exact manifest|C9,11,12|Observe commit before save|
|Save|Atomic checkpoint and completed_round|Coordinator SQLite|Host loss|Contiguous round guard|Separate from Raft|C10|Reopen and reconstruct|
|Evaluation|Server supplies lookup identity|Coordinator receipts|Client lacks independent expectation|Query only|Matching digest required|C13–14|Retain client identity|

11.8A delivery tests cover invalid frames, collection and delayed or lost provisional replies. Its verifier checks the final aggregate and chained bases. The offset comes from checkpoint.load. A staged round takes priority before fresh collection. The fixed relay owns no membership. The dual audit matched-resume flag alone cannot verify healthy execution.
