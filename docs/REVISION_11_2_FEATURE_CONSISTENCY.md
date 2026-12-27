# Revision 11.2: feature consistency audit

`TelemetryExtractor` supplies the same ordered ten-value vector to legacy training, V2 training, held-out scoring, matched operational decisions and native inference. It uses the latest 20 observations per peer, fixed protocol scales and clipping to [0, 1]. No validation or test statistics fit preprocessing. The feature-order and heartbeat-scale regression is in `tests/integration/test_revision11_2.py`.

| Index | Feature | Unit before scaling / rule | Missing or default behavior |
|---:|---|---|---|
| 0 | Mean observed inter-arrival | ms / (2 × configured heartbeat interval) | Zero until a pair of receipts exists |
| 1 | Inter-arrival standard deviation | ms / heartbeat interval | Zero until measured intervals exist |
| 2 | Mean RTT | ms / heartbeat interval | Zero if no matched RTT samples |
| 3 | RTT jitter | ms / heartbeat interval | Zero if no matched RTT samples |
| 4 | Recent loss ratio | missed events / up to 20 events | Counts observed misses, not inferred hidden packet loss |
| 5 | Current missed run | consecutive misses / 20 | Resets on direct receipt |
| 6 | Term delta | positive term change / 5 | `None` and true zero both enter vector as zero |
| 7 | Log-lag delta | positive lag / 20 | `None` and true zero both enter vector as zero |
| 8 | Witness-alive fraction | fresh positives / queried | No query and true zero both enter vector as zero |
| 9 | Local scheduler lag | ms / heartbeat interval | `None` and true zero both enter vector as zero |

The `availability()` side channel distinguishes unmeasured entries, but the existing ten-input classifier does **not** consume that mask. Adding more inputs would change the frozen model architecture; no such change was made in this phase. All vectors are frozen at suspicion, and delayed direct/witness evidence updates only labels after that snapshot.

## Independent distribution check

The predeclared 50 training seeds generated 4,304 candidates; 65 evidence-eligible matched-local decisions supplied the operational comparison. Values below are normalized mean/median, from `training_feature_summary.json` and `operational_eligible_feature_summary.json`:

| Feature | Training | Operational evidence-eligible | Finding |
|---|---:|---:|---|
| Mean interval | 0.655 / 0.594 | 0.503 / 0.501 | Shift toward regular arrivals |
| Interval std | 0.447 / 0.471 | 0.247 / 0.225 | Lower operational variability |
| Loss ratio | 0.225 / 0.200 | 0.056 / 0.050 | Large covariate shift |
| Witness fraction | 0.725 / 1.000 | 0.985 / 1.000 | Evidence gate selects strong witnesses |
| Missed run | 0.040 / 0.050 | 0.050 / 0.050 | Similar short run |
| RTT mean, RTT jitter | 0 / 0 | 0 / 0 | No discriminative measurements in these simulated cohorts |
| Term, log lag, local lag | 0 / 0 | 0 / 0 | Constant in these cohorts |

This gate-selected distribution is materially different from all training candidates. The matched operational simulator intentionally uses a 40 ms heartbeat and the offline stream a 100 ms heartbeat; both are divided by their configured interval, but equivalent normalization does not make their fault and observation distributions identical. The operational simulator passes `rtt_ms=None`; offline training defaults to zero RTT. The vector collapses both states to zero. Native `NativeTelemetry` can observe correlated ACK RTT, term and log progress when present, so native deployment is a third distribution and cannot be inferred from these simulated numbers.

No outcome-driven normalization was fitted because the current ten-feature representation has no defensible train-only estimate for absent operational RTT or a justified way to remove the gate-selection shift. This remains an unresolved transfer limitation, not a corrected-performance claim. A future correction requires predeclared train-only preprocessing and an independent native validation population.
