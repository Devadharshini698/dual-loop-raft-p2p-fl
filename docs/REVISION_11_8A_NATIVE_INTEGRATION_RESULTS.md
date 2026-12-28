# Revision 11.8A native integration results

External ordinary Windows runs retained under work/loopback-* were independently reopened. See results/revision11/11_8a/external_reconstruction.json. N0 51c31441, N1 a53e42d4, N2 762d8d27 and blocked N2 312dd8e4 and c24e6388 each had two rounds of 450 examples from five contributors, exact final weights and bias and checkpoint SHA-256 3fbf15a0575b58e44d2cff4eb712eccc0e53121bddac37641e7c4ebc50008152. The five peers agreed on the Flower manifest entries within each run. In c24e6388 both forwarded tokens matched the node1 connection refusals and controls. Raft recorded indices 27 and 28 at term 48.

Blocked N1 runs 17ce0489 and d7c575aa recorded insufficient consistent clients followed by round out of order and no completed checkpoint. The healthy-only workflow exits before matched_resume_evidence.json is generated, so dual_audit.flower_verified measures presence of matched resume evidence separately.

These runs used externally generated prototype copies. The managed tracked N1 attempt 0fdf68f8 timed out waiting for SuperNode 0. The tracked N2 attempt 704ba8ed failed during Flower extraction with permission denied under flower_native_temp. Both exited 1. The earlier f9e44b38 failure remains preserved.


## Independent ordinary PowerShell runs of repository code

N1, N2, N2-blocked, N2-race and N2-lost each completed two rounds, ten durable client lookups and ten unique contributions across rounds. The verifier checked identical committed prefixes across five peers per run, membership against the journal and exact numerical reconstruction. Final checkpoint SHA-256 was 6ad81f5770eb7791de8b75dbc34299cdbe4b40ebf885d825122e01e73fe24791. These runs used standard Raft with application seed 42. The earlier prototype relay command used ML mode and application seed 10042. Compare within cohorts.

Blocked N1 and N2-unavailable exited 1 with insufficient clients and no completed rounds. Each saw four arrivals per round. The second round could not advance past the missing first round. N2-blocked used a refused application endpoint, two matching independent relay ingress and outgoing frame records, forwarded-only collection, ordinary zero-tensor controls enforced by the collector, and Raft indices 0 and 1 in term 1. No resubmission was invoked. The relay PID in run.json identifies the launched interpreter wrapper. The relay log identifies the worker PID. The runner terminates the relay after the trial.
