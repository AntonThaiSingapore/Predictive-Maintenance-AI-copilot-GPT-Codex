# 04 | Machine learning, validation and explainability

## 1. Model objective
Estimate calibrated probability that a machine has at least ten minutes of unplanned downtime in the next clock hour, conditional on an eligible recent operating hour. This is an operational proxy for proactive maintenance triage. It does not prove that maintenance would prevent the outcome.

## 2. Experiments in sequence
| Order | Method | Why |
| --- | --- | --- |
| B0 | Train-set prevalence (constant) | Minimum probability baseline |
| B1 | Persistence rule / score: previous-hour downtime burden | Tests whether recent disruption is sufficient; report binary rule and continuous prior downtime score |
| B2 | Regularized logistic regression | Interpretable additive baseline; standardized numeric values, train-fitted imputation |
| M1 | Gradient boosting (LightGBM or XGBoost; select one) | Nonlinear feature interactions, tabular data, missingness, class imbalance |
| M2 | Optional random forest | Robust comparator if useful; avoid redundant tuning |
| A1 | Isolation Forest | Unsupervised abnormality score on past features; not a failure probability |

Recommended first model: logistic regression and one boosted-tree model, not LSTM/Transformer. Only 28,310 preliminary eligible labels across five machines; deep sequence models add complexity and need stronger evidence. Compare a recent-hour feature set vs trailing-history set and machine ID ablation. Use train-only class weights if needed; recalibrate any weighted model. Avoid SMOTE across time and avoid synthetic augmentation. Use modest hyperparameter search with fixed seed; choose boosting library based on compatible local install and reproducibility.

## 3. Temporal validation plan
Fixed UTC partitions (label must end inside partition):
- Train: before 2021-05-01.
- Validation: 2021-05-01 through 2021-08-31.
- Final test: 2021-09-01 through 2022-01-02.
Purge origins whose forecast crosses a boundary; do not borrow future labels. Within training use at least three expanding chronological folds where label support is adequate; tune hyperparameters on those folds. Fit preprocessing separately in each fold. Keep validation chronological: first portion (May–June) for probability calibration, second (July–August) for threshold/policy choice; report sample sizes and any insufficient support. Choose final model family by training-fold performance and confirm validation; freeze model, preprocessor, calibrator, features and threshold before final test. No refit using test or threshold changes after seeing test. Record test access and decisions. Validation history may use genuinely past training history at boundaries.

Calibrate with sigmoid/Platt as default; compare isotonic only if calibration subset is adequate. Report uncalibrated and calibrated performance. The prevalence of each partition is already known from feasibility audit, but model performance has not been measured. Add leave-one-machine-out sensitivity using only earlier time for training, held-out machine evaluated in the final period, with no held-out machine labels used for tuning or calibration. Report as transfer experiment, not the main evaluation.

## 4. Metrics and policy
| Metric | Purpose |
| --- | --- |
| Average precision (PR-AUC as AP) | Primary ranking metric with imbalance; report prevalence baseline |
| ROC-AUC | Secondary ranking metric |
| Precision, recall, F1, confusion matrix | Alert utility at frozen threshold |
| Brier score, log loss, calibration plot | Reliability of probabilities |
| False alerts per 100 eligible machine-hours | Operational alert burden |
| Alert rate, positive coverage and alerts per machine | Maintenance workload and fleet imbalance |
| Abstention and unknown-label rate | Data quality; report denominators separately |

Use pooled and per-machine metrics, macro averages (exclude/flag undefined metrics), chronological trend and uncertainty via time-block bootstrap by machine or other documented dependency-aware approach. Include sample size, positive count and confidence interval where meaningful. Keep unknown future outcomes out of scoring but report their number. Compare models on identical origins. Report metrics by seen machine and by periods with and without ongoing downtime. Optional episode-based alert coverage and earliest warning lead time must define event boundaries and avoid counting repeated alerts as independent; no lead-time claim for continuation of a stop.

Threshold policy proposal (owner to review at Gate B): maximize recall subject to no more than 10 false alerts per 100 eligible, labeled machine-hours in threshold-selection validation data; use precision as tie-breaker and show full trade-off curve. If no meaningful operating point exists, show risk rankings without operational alert recommendation. Do not tune on test. Use threshold as alert policy, not as probability itself. Display low risk as below threshold, not safe. Optional warning band only if documented. No score when eligibility fails. Operational utility gate: outperform both prevalence and persistence in test AP; calibrated Brier no worse than prevalence; nontrivial recall at agreed alert burden; report per-machine weaknesses and confidence. These are proposed release criteria, not measured performance or contractual guarantees. If not met, downgrade to experimental benchmark and explain.

## 5. Explainable ML
- Global: permutation importance on held-out data (no further tuning after test), grouped correlated features where appropriate; logistic coefficients on standardized scale as comparison.
- Local: TreeSHAP for boosted-tree raw margin, with background/reference fitted from training only. Show top positive and negative contributions, feature value, units, reference/base score and scale. Verify additivity on explained output. If calibrated probability is shown, explicitly distinguish it from SHAP raw-margin values; do not add raw SHAP values directly to calibrated probabilities.
- For logistic model, explain log-odds via linear contributions or SHAP with correct reference. Explain only the deployed winning model, with same artifact/version.
- Do not interpret correlated variables or SHAP as causal failure mechanisms. Compare recent evidence in event logs before proposing checks.

## 6. Anomaly detection (separate output)
Fit Isolation Forest on training-only past features; use documented reference population and normalize score direction (higher = more unusual). Set illustrative threshold using validation score percentile, e.g. top 5%, and report actual test alert rate, stability, examples and overlap with known downtime burden. No verified anomaly labels exist; do not report anomaly accuracy, precision/recall against a fabricated ground truth. Synthetic cases can exercise UI, not validate real anomaly performance. Show anomaly score separately from probability.

## 7. Required experiment artifacts
Data card, experiment registry (seed, features, fold dates, package versions, parameters, model selection rationale), predictions with origin/split/label availability, calibration curve and test metrics, confusion matrices, PR curves, importance plot, local explanations, model card, threshold policy, model version/hash, test-access record and failure/limitation notes. Include baseline results even if poor. Reproducible local training only; do not train inside deployed web requests.
