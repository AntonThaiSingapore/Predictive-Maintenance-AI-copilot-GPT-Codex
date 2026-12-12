# Showcase 02 | Predictive Maintenance & Industrial AI Copilot

**Industrial equipment reliability · Time-aware machine learning · Explainable AI · Agentic decision support**

**Author:** Anton Thai  
**Portfolio:** https://antonthai.dev  
**Status:** Design and dataset feasibility reviewed (12 December 2026); implementation and model validation pending.

## Executive overview
This independent portfolio case study explores how historical industrial packaging-machine state and alarm logs can be transformed into actionable early warnings of operational downtime. It combines a reproducible Python/SQL machine learning pipeline with a browser-based reliability dashboard and an evidence-grounded Industrial AI Copilot.

The project uses PIADE, a public industrial dataset from five packaging machines observed during 2020–2022. It is a historical replay, not a live factory connection. The application forecasts downtime burden, identifies unusual operating patterns, explains model predictions, and supports human maintenance triage. It does not diagnose confirmed component faults, estimate remaining useful life (RUL), or claim actual downtime savings.

## Business problem and audience
Production engineers, maintenance engineers and reliability managers need to prioritize which machines to investigate, understand recent alarm patterns and plan inspections before operational disruption worsens. The prototype answers:
- Which machine is at elevated risk of at least 10 minutes of unplanned downtime in the next clock hour?
- Which recent observations contributed to that risk?
- What happened in the underlying event logs, and what should an engineer verify?
- How does the warning system perform on unseen historical periods?

## Data and feasibility
| Input | Verified dimensions | Role |
| --- | ---: | --- |
| raw_data.csv | 429,394 × 10 | Source of chronological, boundary-clipped features, labels, event evidence |
| sequences_1h_data.csv | 23,376 × 164 | Published aggregate exploration and reconciliation; not the default forecasting input |
| PIADE_Dataset_Technical_Specification.md | Supplied notes | Context; some claims corrected or qualified by the audit |

Preliminary screening of raw intervals identified 28,310 eligible prediction opportunities with valid next-hour observations, including 5,525 positive outcomes (19.52%). These counts use the specific coverage and operating-activity rules in the dataset audit; they are not model results. The original hourly data contains cross-boundary duration attribution and selective sampling, so a separate time-safe hourly dataset is required.

## Solution architecture
1. Local analytical pipeline: immutable CSV → DuckDB → quality controls → clock-hour features and future targets.
2. ML: prevalence/persistence baselines → logistic regression → gradient-boosted trees, with optional Isolation Forest.
3. Explainability: held-out performance, permutation importance, local SHAP contributions, documented limitations.
4. Historical replay: versioned, bounded evidence and out-of-sample predictions served through a Next.js dashboard on Vercel.
5. Copilot: server-side, read-only tools retrieve evidence and model explanations; the language model synthesizes a cited, uncertainty-aware maintenance briefing.

## Planned application
- Fleet overview with observed reliability metrics and risk by machine.
- Equipment investigation: timeline, alarm Pareto, recent transitions and raw event drill-down.
- Prediction and explanation: one-hour risk, threshold, data quality, contributing features and forecast origin.
- Industrial AI Copilot: historical context, evidence, hypotheses and safe next steps.
- Model validation: chronological split, baselines, calibration, alert burden and per-machine results.
- Clearly separated synthetic scenarios (demonstration only).

## Working with the project
This package contains **documentation, not executable source code**. Extract it into the intended VS Code workspace. Place the two original CSVs under `data/raw/` (or tell Codex their existing paths); retain them unchanged. Read `CODEX_START_PROMPT.md` and `AGENTS.md` before implementation. See the document index below.

| Document | Purpose |
| --- | --- |
| AGENTS.md | Persistent repository rules for Codex |
| CODEX_START_PROMPT.md | Implementation handoff and staged approval gates |
| docs/01_PROJECT_SPEC.md | Product requirements, scope, roadmap and user experience |
| docs/02_DATASET_AUDIT.md | Measured audit, caveats, source provenance |
| docs/03_DATA_ENGINEERING.md | Data contract, time alignment, features and targets |
| docs/04_ML_VALIDATION.md | Experiment design, model selection, evaluation and explainability |
| docs/05_COPILOT_SPEC.md | Tool contracts, orchestration and safety boundaries |
| docs/06_APPLICATION_ARCHITECTURE.md | Application architecture, pages, artifact interfaces |
| docs/07_TEST_ACCEPTANCE.md | Acceptance criteria and evaluation tests |
| docs/08_DEPLOYMENT_RUNBOOK.md | GitHub, Vercel, configuration and rollback |
| docs/09_LEARNING_ROADMAP.md | Step-by-step learning and portfolio narrative |
| source/PIADE_Dataset_Technical_Specification.md | Original user-supplied specification, retained unchanged |

## Data attribution
Tosato, D., Convento, E., Masiero, C., Susto, G. A., & Beghi, A. (2022). *Packaging Industry Anomaly DEtection (PIADE) Dataset*. Zenodo. https://doi.org/10.5281/zenodo.7071747 (version record); concept DOI https://doi.org/10.5281/zenodo.7071746. University of Padua mirror: https://researchdata.cab.unipd.it/1459/. The mirror lists both CSVs under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). Attribute derived data, indicate transformations and keep source licensing distinct from the eventual application code license.

## Results and limitations
No model has been trained or deployed as part of this documentation package. Replace this section with measured holdout results, calibration, alert burden, actual screenshot links and a deployment URL only after the build is validated. The source lacks verified maintenance work orders, component failure labels and sensor traces such as vibration or temperature. A high model risk or an unusual pattern is not a verified failure, and SHAP attribution is not causality.
