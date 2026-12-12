# 09 | Consultant's step-by-step learning and portfolio roadmap

## Phase 1 — Understand the industrial problem
Define unplanned downtime, planned stops, idle and performance loss. Map the distinction between detecting an unusual state, forecasting a future burden and diagnosing a component. Study availability and downtime denominators; describe why predicting next-hour disruption is valuable for prioritizing inspection. Deliverable: a one-page problem statement and measurable target. Review: can you explain why RUL is not possible here?

## Phase 2 — Explore the actual data (SQL and Python)
Use DBGate connected to local DuckDB to inspect schema, counts, five machines, raw event timestamps and state/alarm distributions. Use Python for profiling and charts. Explore Pareto of alarms by observed minutes and activation counts, time trends, gap heatmaps, state transitions, speed patterns and counter anomalies. Compare original published hours to rebuilt wall-clock hours. Deliverable: data card, EDA report, reconciled feature source. Review: can you explain why row count differs from elapsed time and why missing hours are not zero?

## Phase 3 — Build targets and feature engineering
Reconstruct every clock hour, define eligibility at T and next-hour burden label. Learn lagging, rolling statistics, EWMA, categorical encoding and missingness. Inspect examples where future events cross boundaries. Deliverable: validated feature table, label manifest and leakage tests. Review: can you explain why future elapsed values and next-row shifting are dangerous?

## Phase 4 — Establish baselines and machine learning
Learn logistic regression (log-odds, probability, regularization), decision trees and gradient boosting (sequential improvement, nonlinear interactions). Compare prevalence and persistence first; use time-aware cross-validation and avoid tuning on test. Deliverable: reproducible experiment log and frozen candidate. Review: does ML provide value beyond “recent downtime predicts future downtime”?

## Phase 5 — Evaluate like an industrial engineer
Learn precision, recall, average precision, ROC-AUC, calibration, Brier score and decision thresholds. Translate false alerts into maintenance workload per 100 eligible hours. Compare all machines, not merely pooled accuracy. Deliverable: model card, performance plots, threshold trade-off. Review: what is the cost of false warnings and missed disruptions? What is the abstention policy?

## Phase 6 — Explainable and unsupervised ML
Learn permutation importance, SHAP local contributions and correlation caveats; study Isolation Forest as anomaly detection without labels. Inspect actual event history for selected high-risk and missed-risk examples. Deliverable: explanation and anomaly evidence. Review: can you distinguish a feature contribution from a verified root cause?

## Phase 7 — Build Industrial AI Copilot
Learn tool calling, typed data retrieval, context grounding, evidence citations, agent loop, safety and evaluation. Use deterministic analytical functions for numeric facts; LLM for synthesis and hypotheses. Compare with a no-LLM evidence summary. Deliverable: read-only agent and evaluation set. Review: can it refuse unknown alarm meanings and future data, while still being useful?

## Phase 8 — Build the product and deploy
Use historical replay, fleet view, equipment detail, forecast, explanation, evaluation and scenario pages. Export compact artifacts, integrate server-side Copilot and fallback, test locally then use approved GitHub/Vercel release. Deliverable: working showcase URL, screenshots, README and reproducible instructions. Review: does the page make clear what is measured versus simulated and that it is not a live factory system?

## Phase 9 — Portfolio story and extension
Present the problem, dataset audit findings, corrected feature engineering, model comparison, real holdout metrics, explainability, Copilot evidence and limitations. Emphasize applied mathematics, manufacturing domain judgment and engineering rigor. Do not invent savings; explain possible value and what additional data would be required for a real deployment (OEM code dictionary, work orders, component failures, reliable live state/telemetry, maintenance cost and outcomes). Extend the learned methods to Showcase 03 process optimization and Showcase 04 semiconductor manufacturing only after this case study is validated.
