# Revision 11.4 research verdicts

These verdicts apply to the predeclared **five-seed, 24-scenario simulator development cohort**. They are not native Flower, multi-host or production-network claims. All 1560 trials completed with exact reference-model digests, committed-prefix consistency and zero duplicate applications.

| Hypothesis | Verdict | Evidence and boundary |
|---|---|---|
| H11 Conventional recovery effectiveness | **Supported for election suppression; not for FL latency** | F/H reduce mean elections from 1.04 to 0.23 and unnecessary handovers from 0.12 to 0, but each is 24.21 ms slower than A on mean checkpoint duration; G alone is near neutral and caused 16 CheckQuorum step-downs. |
| H12 Independent application delivery | **Supported in this simulator cohort** | Ungated generic K improves over A by 123.38 ms; on the stronger H baseline, I improves by 160.23 ms. Both retain exact model recovery. |
| H13 Witness-selection effectiveness | **Contradicted at the predeclared practical margin** | Clean selection-only C–M is +1.48 ms with interval crossing zero; J–I is +5.25 ms with +5394 bytes, well under the 40 ms practical threshold. |
| H14 Combined recovery effectiveness | **Contradicted as a meaningful advantage over the simpler I** | D versus I is +0.59 ms, interval [-6.70, 8.68], and D costs +7841 bytes. J is the fastest mean but only 5.25 ms ahead of I. |
| H15 Correctness and operational cost | **Supported only as bounded measured invariants** | All 1560 trials complete with exact model, consistent prefixes and zero duplicate application; forwarding and PreVote costs are measured. Worst F–A regression is 993.92 ms, so tail harm remains important. |

**Strongest simpler comparator:** I (PreVote + CheckQuorum + ungated generic forwarding) when consensus stability is required. K (standard Raft + ungated generic forwarding) is even simpler and cheaper, with a modestly higher mean duration than I. CheckQuorum alone provides no measured application benefit in this cohort. The main research contribution that survives these controls is the integration and controlled measurement of duplicate-safe application forwarding with Raft recovery; a distinct performance novelty for witness-based peer ranking is **not** established. This is a revision to the proposed mechanism claim, not a claim that Raft or forwarding was invented here.

**Recommendation for 11.5:** do not retune witness selection to chase this cohort. First confirm results on the reserved independent seeds and inspect the harmful persistent-partial/no-witness cases. If witness ranking remains under the predeclared effect margin, simplify the deployed design toward generic forwarding and present witness evidence as an optional diagnostic/advisory mechanism. Native Flower forwarding remains unvalidated, and the optional PreVote/CheckQuorum code exists only in the deterministic simulator.
