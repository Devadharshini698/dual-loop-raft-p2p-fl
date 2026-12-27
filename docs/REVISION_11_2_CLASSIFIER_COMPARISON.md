# Revision 11.2: independent classifier comparison

Training uses complete seed blocks 52000–52049, temperature fitting uses validation seeds 53000–53014 and held-out scoring uses seeds 54000–54029. All eight methods see the same ordered ten features and 2,623 held-out candidates. M6 and M7 use **simulator truth for diagnostic training only** on the legacy-resolved training subset; they are neither deployable models nor mathematical upper bounds. M0 uses the V2 training-label majority. The existing neural models and a small NumPy multinomial logistic comparator were trained with the same chronological blocks and existing learning rate; no held-out labels tuned them.

## Uncalibrated held-out results

Coverage is the fraction with maximum predicted probability ≥0.60 and normalized entropy ≤0.75, **not** the number of operational interventions. All values below come from `classification.json`; full per-class metrics, 3×4 confusion matrices, probability distributions, reliability bins and per-seed scores remain in that artifact and `prediction_ledger.jsonl`.

| Model | Accuracy | Macro-F1 | Weighted F1 | Balanced accuracy | Crash recall | Brier ↓ | ECE ↓ | NLL ↓ | Coverage |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| M0 majority | .558 | .239 | .400 | .333 | .000 | .581 | .099 | .962 | .000 |
| M1 legacy local NN | .649 | .671 | .655 | .753 | 1.000 | .419 | .028 | .605 | .647 |
| M2 legacy dual NN | .627 | .655 | .631 | .742 | 1.000 | .428 | .042 | .614 | .567 |
| M3 V2 local NN | .697 | .626 | .682 | .731 | 1.000 | .449 | .173 | 1.314 | .857 |
| M4 V2 dual NN | .718 | .651 | .711 | .752 | 1.000 | .444 | .163 | 1.283 | .826 |
| M5 V2 logistic | .771 | .743 | .766 | .805 | 1.000 | .422 | .151 | .771 | .300 |
| M6 truth local diagnostic | .820 | .787 | .820 | .847 | 1.000 | .226 | .027 | .344 | .897 |
| M7 truth dual diagnostic | .836 | .802 | .838 | .862 | 1.000 | .214 | .032 | .332 | .894 |

All 270 test crash candidates were predicted crash by M1–M7, but M1/M2 also predicted crash for 180 true links, M3/M4 for 360 true links and M5 for 180 true links. This is **classification recall on a synthetic held-out corpus**, not observed leader crash detection or a justified crash intervention. The test truth supports are 889 link, 270 crash and 1,464 healthy/slow. V2 local link recall is .328 versus legacy local .712; V2 logistic link recall is .557. Majority-class prevalence affects pooled accuracy and weighted F1.

Paired seed-block macro-F1 difference (second minus first; 30 seed blocks, approximate normal 95% interval):

| Pair | Mean difference | Interval |
|---|---:|---:|
| M1 → M3 | −.014 | [−.093, .066] |
| M2 → M4 | +.024 | [−.048, .096] |
| M3 → M4 | +.024 | [.008, .040] |
| M3 → M5 | +.120 | [.104, .135] |
| M1 → M6 | +.148 | [.078, .218] |

The paired mean and pooled F1 difference need not match because each seed has different support. V2 supervision does not establish an improvement over legacy for the neural models. Logistic regression outperforms the V2 neural models on this development population, so greater classifier complexity is not justified by these results. The diagnostic truth-trained gap indicates that supervision quality matters, but also contains the same resolved-subset selection bias.

## Supplementary equal-candidate training budget

The primary legacy models received 4,254 resolved training labels, while V2 models received 2,079. To separate this coverage difference from label quality, the supplementary `budget_matched.json` retrains legacy local and dual on **exactly the 2,079 candidate identities that V2 resolves**. Candidate features, seed blocks, initialization, update count, validation and test cohorts are identical; only the supervised label and its evidence-dependent release/weight differ. This was added after the primary development comparison and must be treated as supplementary exploration, not confirmatory testing.

| Equal-candidate policy | Held-out macro-F1 | Accuracy |
|---|---:|---:|
| Legacy local | .655 | .726 |
| V2 local | .626 | .697 |
| Legacy dual | .711 | .772 |
| V2 dual | .651 | .718 |

The paired V2-minus-legacy per-seed mean macro-F1 is −.017 for local (approximate 95% interval [−.047, .012]) and −.063 for dual ([−.084, −.043]). V2 does not improve neural classification even when training candidate count is matched. Different V2/legacy labels and resolution times still legitimately change the update order and confidence weight; this comparison is a controlled label-policy comparison, not a pure label-value intervention.

## Validation-only temperature calibration

Temperatures were selected by validation NLL only, then applied unchanged to test probabilities. Argmax classes and thus macro-F1 are unchanged. V2 local NLL decreased from 1.314 to .903 but test ECE **worsened** from .173 to .303 and decision coverage fell from .857 to .240. V2 dual NLL decreased 1.283→.894 while ECE worsened .163→.294. Logistic NLL decreased .771→.756 and ECE improved .151→.114. Calibration is therefore not uniformly beneficial. The primary operational trials use uncalibrated predictions and retain the fixed 0.60 gate.

These are development results from deterministic simulation. They do not prove native classifier calibration, physical-network performance or causal recovery benefit. A new untouched population is required for confirmatory claims.
