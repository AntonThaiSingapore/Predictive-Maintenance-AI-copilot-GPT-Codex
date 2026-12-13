# Showcase 02 | Predictive Maintenance & Industrial AI Copilot

**Industrial equipment reliability · Time-aware machine learning · Explainable AI · Agentic decision support**

**Author:** Anton Thai  
**Portfolio:** https://antonthai.dev  
**Status** · Gate A data-readiness review. The local pipeline, audit and EDA are implemented. Model validation and the replay application are scheduled for later gates.

## Executive overview
This independent portfolio case study explores whether historical packaging-machine state and alarm logs can support early warnings of operational downtime. The implemented Python and DuckDB pipeline verifies the source, reconstructs UTC machine hours and produces the evaluation cohort. Later gates add model validation, a reliability dashboard and an evidence-grounded Industrial AI Copilot.

The project uses PIADE, a public dataset from five industrial packaging machines observed during 2020–2022. The planned application will replay historical conditions, estimate next-hour downtime burden and present evidence for human maintenance triage. Verified component diagnoses, remaining useful life and actual downtime savings require other evidence.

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
| sequences_1h_data.csv | 23,376 × 164 | Published aggregate exploration and reconciliation |
| PIADE_Dataset_Technical_Specification.md | Supplied notes | Context; some claims corrected or qualified by the audit |

Gate A reconstructed 76,779 machine-hours, including 31,154 with no observations. Of 29,078 origins eligible from past evidence, 28,312 have evaluable next-hour outcomes and 5,525 meet the ten-minute threshold (19.51%). Quarantining the actual overlap portions restores two negative origins relative to the preliminary audit. The published hourly state fractions match start-hour attribution for every row and are used for reconciliation. See the [data card](docs/10_DATA_CARD.md) and [Gate A review](docs/12_GATE_A_REVIEW.md).

## Solution architecture
1. Local analytical pipeline: immutable CSV → DuckDB → quality controls → clock-hour features and future targets.
2. Planned ML: prevalence/persistence baselines → logistic regression → gradient-boosted trees, with a separate Isolation Forest score.
3. Explainability: held-out performance, permutation importance, local SHAP contributions, documented limitations.
4. Historical replay: versioned, bounded evidence and out-of-sample predictions served through a Next.js dashboard on Vercel.
5. Planned Copilot: server-side, read-only tools retrieve replay evidence and model explanations. The default briefing uses deterministic evidence summaries.

## Planned application
- Fleet overview with observed reliability metrics and risk by machine.
- Equipment investigation: timeline, alarm Pareto, recent transitions and raw event drill-down.
- Prediction and explanation: one-hour risk, threshold, data quality, contributing features and forecast origin.
- Industrial AI Copilot: historical context, evidence, hypotheses and safe next steps.
- Model validation: chronological split, baselines, calibration, alert burden and per-machine results.
- Clearly separated synthetic scenarios (demonstration only).

## Working with the project
This dedicated checkout contains the local analytics package, SQL transformations and Gate A tests. Use CPython 3.11 and the pinned [Gate A requirements](requirements-gate-a.txt). The reference build used Python 3.11.14, DuckDB 1.2.1, pandas 2.3.3 and Matplotlib 3.10.7 on Linux x86-64. Keep the supplied input bytes unchanged. The build verifies both CSVs and the source notes against the audit before reading data.

**Linux or macOS shell**

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements-gate-a.txt
.venv/bin/python -m analytics.gate_a
.venv/bin/python -m unittest discover -s tests -v
```

**Windows PowerShell**

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-gate-a.txt
.\.venv\Scripts\python.exe -m analytics.gate_a
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Run the commands from the repository root. CSVs default to `data/raw/`. For files elsewhere, pass `--raw <path>` and `--published <path>` to `analytics.gate_a`. For an independent rebuild, add `--output data/processed/gate-a-v1-check` and set the `PIADE_GATE_A_OUTPUT` environment variable to the resulting path when running tests. The command requires a new output directory so a reviewed bundle cannot be overwritten on retry.

The default local bundle lives in `data/processed/gate-a-v1/` and includes `piade.duckdb`, typed Parquet, `QA.md`, `EDA.md`, `split_counts.csv`, the coverage and other EDA figures, and a checksummed `manifest.json`. The two CSVs predate Gate A in the initial Git commit. The current ignore rule protects future untracked inputs and derivatives. See the [workspace decision](docs/DECISIONS.md#workspace-and-source-control) before release.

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
| docs/10_DATA_CARD.md | Verified source, quality, cohort and replay assumptions |
| docs/11_FEATURE_TARGETS.md | Implemented feature, target and split contract |
| docs/12_GATE_A_REVIEW.md | Gate A delivery and measured acceptance results |
| docs/DECISIONS.md | Engineering decisions and open owner reviews |
| source/PIADE_Dataset_Technical_Specification.md | Original user-supplied specification, retained unchanged |

## Data attribution
Tosato, D., Convento, E., Masiero, C., Susto, G. A., & Beghi, A. (2022). *Packaging Industry Anomaly DEtection (PIADE) Dataset*. Zenodo. https://doi.org/10.5281/zenodo.7071747 (version record); concept DOI https://doi.org/10.5281/zenodo.7071746. University of Padua mirror: https://researchdata.cab.unipd.it/1459/. The mirror lists both CSVs under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). Attribute derived data, indicate transformations and keep source licensing distinct from the eventual application code license.

## Results and limitations
Gate A evaluates data readiness. Reporting latency is unknown, so historical features assume interval states become observable at the start and their elapsed time accrues up to the replay origin. Checking completed intervals alone retains 615 of 29,078 past-eligible origins. This makes the start-availability assumption material to interpreting any later model results. The source lacks verified maintenance work orders, component failure labels and sensor traces such as vibration or temperature. Model and deployment results will be added after their approval gates.
