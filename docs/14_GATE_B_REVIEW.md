# Gate B model validation review

**Disposition** · GO for experimental historical replay. Anton Thai approved Gate C. The frozen model passed the prespecified fleet-level utility checks, and the operating point shows substantial machine-to-machine variation.

## Frozen model and evaluation

The three expanding training folds selected regularized logistic regression with trailing history and machine ID. Its mean average precision (AP) was **0.5330**. The best XGBoost candidate reached **0.5261** and the best logistic model without machine ID reached **0.5193**. Trailing state features represent recent persistence and repeated disruption. Machine identity can capture different operating regimes among the five known machines, which makes the separate transfer experiment important. The locked-test XGBoost AP was slightly higher than logistic. The training-fold decision governs the selected artifact. [Frozen protocol](13_GATE_B_PROTOCOL.md) · [Candidate grid and scores](../data/processed/gate-b-v1/frozen/candidate_selection.csv)

The final estimator fitted 14,572 labeled training rows. May–June calibrated on 3,656 rows. July–August selected the alert threshold on 2,885 rows. The selected cutoff is **0.3080444563700931**, based on maximum recall within the budget of ten false alerts per 100 evaluable machine-hours. The validation operating point reached 53.9% recall and 9.98 false alerts per 100. The final test contained 7,199 evaluable origins and 1,320 positives. The model and all comparator thresholds were frozen and checksummed before the first test query. [Frozen lock](../data/processed/gate-b-v1/frozen/lock.json) · [Test access record](../data/processed/gate-b-v1/test_access.jsonl)

| Model | Locked-test AP | Brier | Alert precision | Recall | False alerts / 100 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Train prevalence | 0.183 | 0.1499 | — | 0.0% | 0.00 |
| Prior downtime, calibrated | 0.380 | 0.1360 | 43.6% | 34.8% | 8.28 |
| **Logistic, selected** | **0.479** | **0.1240** | **53.9%** | **43.0%** | **6.72** |
| XGBoost | 0.482 | 0.1222 | 53.4% | 43.9% | 7.03 |

The selected model caught 567 positives, missed 753 and produced 484 false alerts. AP had a 95% time-block interval of 0.437–0.520. The paired gain over persistence had a 95% interval of 0.073–0.124. The default fixed persistence rule, which alerts when the previous hour had at least ten downtime minutes, reached 40.3% recall with 10.43 false alerts per 100. Logistic's uncalibrated Brier was 0.1234. The frozen sigmoid was slightly worse on test and still passed the Brier criterion against prevalence. [Experiment report](../data/processed/gate-b-v1/evaluation/EXPERIMENT.md) · [Probability and ranking plots](../data/processed/gate-b-v1/evaluation/ranking.png) · [Reliability plot](../data/processed/gate-b-v1/evaluation/calibration.png)

## Limits that matter for replay

- The test grid contains 14,700 origins. Past data and operating rules caused 7,274 abstentions (49.5%). There were 227 additional past-eligible origins with unknown outcomes. The model scored eligible origins independently of retrospective label availability.
- The frozen `s_2` operating point yielded 29.09 false alerts per 100 evaluable hours. Recall on `s_4` and `s_5` was 8.0% and 5.6%, respectively. On the 6,407 origins with a known state other than downtime immediately before the forecast, recall was 31.0%. With downtime already ongoing it was 78.9%. The target includes continued stops, so these are burden results.
- Independent leave-one-machine-out runs reused only the other four machines for selection, calibration and policy. Their AP ranged from 0.242 to 0.675 across the five excluded units. This is evidence about these archived units and dates. Generalization to a different line or logging system requires additional data.
- Grouped importance found the largest AP drops when shuffling recent stops and alarms, then machine identity. Linear SHAP used the frozen training reference across 7,426 eligible test origins and recovered the raw log-odds with maximum absolute error of 1.78e-15. Calibrated probabilities and signed contribution values have different units. The example alarm evidence ends at the origin and preserves opaque code IDs.
- Isolation Forest used 14,948 eligible training origins and a July–August cutoff at the 95th score percentile. It flagged 149 of 2,966 validation origins (5.02%) and 278 of 7,426 test origins (3.74%). Of the 277 flags with known outcomes, 117 reached the downtime burden. This is overlap with a measured operational outcome. Actual anomaly status remains unverified.
- Event delivery timing and OEM alarm meanings remain unverified. The owner-approved event-at-start assumption supports historical replay. Under interval-close availability, Gate A found that only 615 of 29,078 past-eligible origins pass the same eligibility rule. The experiment keeps deployment claims conditional on new timing evidence.

## Acceptance checks

| Check | Status | Evidence |
| --- | --- | --- |
| Isolated environment and rebuild | Pass | Offline Linux x86-64 CPU environment with Python 3.11.14, scikit-learn 1.9.1 and XGBoost 3.2.0. `pip check` passed. Two independent fits reproduced all six frozen artifacts. All 32 evaluated data and report artifacts match byte for byte. The run manifests and logs carry their own timestamps. |
| Chronological folds and preprocessing | Pass | Three expanding folds train before their validation labels. Tests verify boundary handling, isolated medians, unseen categories, and both supported SHAP paths. |
| Comparators, calibration and threshold | Pass | Four models share 7,199 evaluable test keys. May–June fits sigmoid calibration. The lock records the July–August precision/recall trade-off, threshold and a checksum before test access. |
| Fleet-level utility | Pass | AP exceeds prevalence and persistence. Brier is below prevalence. Recall exceeds 20% and the false-alert rate is below ten per 100 evaluable hours. |
| Machine results and transfer | Pass | All five machine slices, macro metrics, monthly trends, block intervals, and independently fitted transfer results are reported. `s_2` exceeds the fleet budget at the shared operating point. |
| Explanation and anomaly artifacts | Pass | All explanation rows reconstruct their margins from training-reference contributions. Evidence timestamps satisfy the origin cutoff. Anomaly scores use a separate training fit and validation percentile. |
| Artifact separation | Pass | Prediction and anomaly Parquet omit retrospective outcomes and their availability flags. A separate outcome artifact joins by machine and origin for scoring. |
| Gate B and Gate A regression suites | Pass | All 11 Gate B tests and 14 Gate A tests passed, including the independent rebuild check. |
| Network install and Windows/macOS | Not run | PyPI resolution was unavailable in the sandbox. The Linux reference environment was built from cached packages. |
| Replay app, Copilot, and deployment | Not run | Gate C and release work await approval. |

The presentation check revised the precision–recall reference and the two attainable constant-score policies using the stored curves and summaries. The original evaluation manifest is retained beside the revised run manifest. The correction used no additional test read. Both builds reproduced the same metrics, decisions and corrected figures.

## Deliverables and run steps

- [Fit and evaluation entry point](../analytics/gate_b.py) · [Dependency lock](../requirements-gate-b.txt) · [Gate B tests](../tests/gate_b/)
- [Model card](../data/processed/gate-b-v1/evaluation/MODEL_CARD.md) · [Experiment report and seven figures](../data/processed/gate-b-v1/evaluation/EXPERIMENT.md) · [Threshold policy](../data/processed/gate-b-v1/evaluation/THRESHOLD_POLICY.md)
- [Predictive rows](../data/processed/gate-b-v1/evaluation/predictions.parquet) · [Retrospective outcomes](../data/processed/gate-b-v1/evaluation/retrospective_outcomes.parquet) · [Local SHAP contributions](../data/processed/gate-b-v1/evaluation/local_contributions.parquet) · [Anomaly scores](../data/processed/gate-b-v1/evaluation/anomaly_scores.parquet)
- [Evaluation manifest](../data/processed/gate-b-v1/evaluation/manifest.json) · [Metrics and utility decision](../data/processed/gate-b-v1/evaluation/results.json) · [Test-access log](../data/processed/gate-b-v1/test_access.jsonl)

Use the approved Gate A bundle and the pinned runtime. Setup commands for bash and PowerShell are in the project README. In the current Linux workspace, the verified interpreter lives under `data/processed/.gate-b-environment/bin/python`. Run both phases on a fresh output path from the repository root.

```bash
ml_python="$PWD/data/processed/.gate-b-environment/bin/python"
run_path="$PWD/data/processed/gate-b-v1-rerun"
"$ml_python" -m analytics.gate_b fit --output "$run_path"
"$ml_python" -m analytics.gate_b evaluate --output "$run_path"
PIADE_GATE_B_OUTPUT="$run_path" PIADE_GATE_B_REPRODUCTION="$PWD/data/processed/gate-b-v1" \
  "$ml_python" -m unittest discover -s tests/gate_b -v
"$ml_python" -m unittest discover -s tests -v
```

## Owner approval

Anton Thai approved Gate C to build the historical replay around the frozen logistic probabilities, historical alert decisions, machine and coverage caveats, and separate anomaly score. The measured utility supports a portfolio benchmark with human interpretation. Live maintenance policy or new machine-level cutoffs would need a separate operational validation. [Gate C review](15_GATE_C_REVIEW.md)
