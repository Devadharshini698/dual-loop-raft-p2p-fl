# Evidence guard analysis

The guard kept standard Raft timing during ambiguous silence. It applied
a fixed, bounded link extension after fresh same-boot corroboration.
Evidence must belong to the current target, term and probe. Every
comparable arm used the same voting and incremental log code.

In the three-voter cell, the guard reduced election starts from 17 to 9.
In each five-voter cell, it reduced them from 10 to 5. The changes came
from the two partial-outage trials in each cell. Mean partial-outage
recovery went from 1,068.9 to 587.0 ms at three voters and from 665.6 to
469.3 ms at five. Crash and checkpoint recovery tied in those cells.
Witness-only matched the guard on those same seeds. Neither standard nor
the guard recorded an unnecessary handover in those cells, so the
election-count result should not be reported as a handover reduction.

The freshness ablation issued six interventions per three- and five-voter
cell versus two for the reference guard. It reduced elections from nine
to six at three voters and left five-voter election totals unchanged.
These outcomes show that stale evidence changes the intervention
population. They do not establish that relaxing freshness is safe
under a broader fault distribution. Removing agreement made no
difference in those cells. Removing timeout advice restored standard
timing outcomes.

Each decision remains constrained to the current follower and matching
term. One probe round can advise once per observed silence. The nominal
375 ms bound is measured from the last locally observed contact.
New contact starts a new observation period. A peer that cannot hear
the leader and has no corroborating positive evidence keeps standard Raft
timing. Two seed blocks cannot establish tail guarantees or minimum
witness coverage outside the sampled network.

The pilot covered a partial path break and true crashes. Complete
isolation, asymmetric delivery, overlapping fault and slowdown scenarios
are in the wider configuration. The pilot did not independently vary
witness delay or shared-route failures.

[Study and exact results](ABLATION_STUDY.md)
