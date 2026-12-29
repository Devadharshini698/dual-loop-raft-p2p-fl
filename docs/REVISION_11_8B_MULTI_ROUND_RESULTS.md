# 11.8B multi round results

Development run aa278de7 failed at extraction in the managed terminal. Ordinary PowerShell run 41f0deea completed four of five requested rounds. Flower reported three fit results and two failures at round five. The application rejected the round for insufficient consistent clients. The CLI returned zero while the wrapper exited one. No fifth checkpoint exists. All five peer logs matched for the four committed rounds. Protocol amendment 1 adds diagnostics for one further development attempt.

Same-seed diagnostic c656037b reached five committed manifests, five members each, indices 0–4 term 1. The five-round held-out accuracy was 1.0 on this synthetic workload. Independent reconstruction checked all five journal hashes and final arrays with zero error. The original four-round outcome remains in the ledger. The initial two fit failures are unexplained.
