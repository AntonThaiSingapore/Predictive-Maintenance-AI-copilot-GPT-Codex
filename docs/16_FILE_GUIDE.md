# Source files and responsibilities

This guide maps the handwritten files to the work they perform. Start with the entry point for the stage you want to understand. The [learner walkthrough](17_LEARNER_GUIDE.md) follows a clock hour through the stages.

```text
source/                         Original supplied documentation
data/raw/                       Original production CSV inputs
analytics/                       Python entry points, DuckDB SQL and training
  sql/                           Raw intervals to clock hours and origins
  ml/                            Model protocol, fit, evaluation and explanations
data/processed/                 Local Gate A and Gate B outputs
web/                             Next.js app, lockfile, API tests and browser tests
  src/app/                       Pages and HTTP route handlers
  src/components/                Interactive views
  src/lib/                       Shared types, display rules and fictional cases
  src/server/                    Private data store, time scope and evidence tools
  replay-data/                   Generated, private replay shards and figures
tests/                          Analytics and export regression checks
docs/                           Specifications, decision records and learner guides
```

## Python and SQL

| File | Functions and place in the pipeline |
| --- | --- |
| [analytics/__init__.py](../analytics/__init__.py) | Marks the analytics directory as the importable package used by `python -m analytics…`. |
| [analytics/contract.py](../analytics/contract.py) | Defines machine IDs, 100 ns ticks, coverage and eligibility thresholds, label version, and dates. `connect` configures DuckDB in UTC and creates the SQL macros. `run_sql` runs the named transformation. |
| [analytics/ingest.py](../analytics/ingest.py) | `file_hash` and `verify_sources` check input identity. `published_schema` discovers the 130 alarm columns. `ingest` loads typed CSVs and verifies dimensions and machines. |
| [analytics/gate_a.py](../analytics/gate_a.py) | `run` is the verified ingestion and feature-build entry point. It stages the database, calls SQL and QA, writes Parquet and reports, and releases a checksummed bundle. |
| [analytics/studies/downtime_review.py](../analytics/studies/downtime_review.py) | `gap_output` audits counter evidence around gaps. `major_stop_support` counts observable longer-horizon outcomes. `threshold_policy` selects machine cutoffs on validation and compares frozen scores on the historical test. |
| [analytics/sql/01_intervals.sql](../analytics/sql/01_intervals.sql) | Transforms numeric endpoints into exact ticks. Builds raw quality flags, previous interval context, transition and alarm start markers, and downtime episode keys. |
| [analytics/sql/02_hours.sql](../analytics/sql/02_hours.sql) | Intersects intervals with clock hours, counts union coverage, marks conflicts, and produces hour, alarm and transition tables. An empty bucket remains explicitly unobserved. |
| [analytics/sql/03_origins.sql](../analytics/sql/03_origins.sql) | Builds past-only lags and rolling windows. Joins the exact following hour in a separate label table and measures closure-only eligibility as a sensitivity check. |
| [analytics/qa.py](../analytics/qa.py) | `audit_raw` checks source integrity and time issues. `reconcile_published` compares both CSVs. `verify_derived` guards the new tables. `compare_preliminary` and `cohort` explain attrition. |
| [analytics/eda.py](../analytics/eda.py) | `explore` turns DuckDB summaries into coverage, operating, alarm, monthly and correlation tables. The plotting functions produce the Gate A figures. |
| [analytics/reporting.py](../analytics/reporting.py) | Formats common Markdown tables and writes `QA.md` and `EDA.md` from measured values. |
| [analytics/gate_b.py](../analytics/gate_b.py) | `fit` trains and freezes model and policy artifacts. `verified_lock` checks their data, runtime and hashes. `evaluate` logs access to the final test and calls evaluation after the checks. |
| [analytics/ml/__init__.py](../analytics/ml/__init__.py) | Marks the training and evaluation subpackage. |
| [analytics/ml/protocol.py](../analytics/ml/protocol.py) | Records inputs, folds, seeds, settings, alert criteria and permutation groups. `Candidate` and `candidate_grid` describe the logistic and XGBoost comparisons. |
| [analytics/ml/data.py](../analytics/ml/data.py) | `DataBundle.read_role` loads one allowed chronological role and verifies evidence timing. `labeled`, `labels` and `cohort_counts` distinguish score eligibility from label availability. |
| [analytics/ml/models.py](../analytics/ml/models.py) | `build_pipeline` creates each candidate's train-fitted preprocessing and model. `cross_validate` ranks candidates within earlier folds. `fit_risk` fits, calibrates and chooses a validation threshold. `fit_anomaly` trains the independent Isolation Forest. |
| [analytics/ml/metrics.py](../analytics/ml/metrics.py) | Computes rankings, probability errors, confusion metrics and alert burden. `select_policy` uses the validation threshold sweep. `uncertainty` resamples weeks by machine. `utility_gate` applies the frozen test criteria. |
| [analytics/ml/explain.py](../analytics/ml/explain.py) | `contributions` computes exact linear contributions or native TreeSHAP. `explanation_tables` verifies additivity and labels units. `permutation_importance` tests grouped importance. `local_examples` retrieves past-hour alarm evidence. |
| [analytics/ml/evaluate.py](../analytics/ml/evaluate.py) | `run_evaluation` scores the common holdout, compares machine slices and transfers, and writes separate forecast, outcome, explanation and unusualness artifacts. |
| [analytics/ml/report.py](../analytics/ml/report.py) | `render_reports` turns saved metrics into the experiment report, model card and threshold report. Plot functions report ranking, calibration, policy, confusion and other diagnostic views. |
| [analytics/gate_c.py](../analytics/gate_c.py) | `run` verifies the Gate A and B lineage. `export_snapshots` projects the frozen predictions and usable history. `export_events` clips UTC-day fragments and preserves exact tick offsets. `export_outcomes` writes retrospective records to a separate directory. |

## Web pages and components

| File | Functions and place in the app |
| --- | --- |
| [web/src/app/layout.tsx](../web/src/app/layout.tsx) | `Layout` supplies the page shell, skip link, local font, navigation, metadata and case study footer. |
| [web/src/app/page.tsx](../web/src/app/page.tsx) | `ReplayPage` renders the initial server-side snapshot from an exact origin. Invalid selections get an explicit error. |
| [web/src/app/loading.tsx](../web/src/app/loading.tsx) | `Loading` supplies an accessible status during route transitions. |
| [web/src/app/validation/page.tsx](../web/src/app/validation/page.tsx) | `ValidationPage` displays stored fleet and per-machine metrics, transfer results and the actual Gate B plots. |
| [web/src/app/scenarios/page.tsx](../web/src/app/scenarios/page.tsx) | `ScenariosPage` supplies a dedicated simulation route. |
| [web/src/app/methodology/page.tsx](../web/src/app/methodology/page.tsx) | `MethodologyPage` describes data lineage, training, time scope and dataset attribution. |
| [web/src/app/globals.css](../web/src/app/globals.css) | Defines typography, colors, keyboard focus, responsive grids, charts, tables, status treatments and mobile layouts. |
| [web/src/components/Header.tsx](../web/src/components/Header.tsx) | `Header` handles active-route navigation and identifies the current historical or simulation mode. |
| [web/src/components/ReplayConsole.tsx](../web/src/components/ReplayConsole.tsx) | `ReplayConsole` handles UTC selection, machine ranking and atomic replacement of replay context when a request finishes. |
| [web/src/components/MachinePanel.tsx](../web/src/components/MachinePanel.tsx) | `StateHistory`, `ForecastPanel` and `AlarmPanel` render measured evidence. `EvidencePanels` loads paginated events and requests a separate outcome on user action. |
| [web/src/components/CopilotPanel.tsx](../web/src/components/CopilotPanel.tsx) | `CopilotPanel` sends one question plus its current scope. `Answer` renders the briefing and expandable citations with ordinary React text. |
| [web/src/components/ScenarioBrowser.tsx](../web/src/components/ScenarioBrowser.tsx) | `ScenarioBrowser` switches among fictional examples and mounts a scenario-scoped briefing. |
| [web/src/app/walkthrough/page.tsx](../web/src/app/walkthrough/page.tsx) | The guided demo links readers to a specific historical alert, SHAP evidence, Copilot, retrospective outcome, abstention and validation. |
| [web/src/components/SavingsSimulation.tsx](../web/src/components/SavingsSimulation.tsx) | `SavingsSimulation` validates scenario assumptions and calculates hypothetical recovered time, gross value and net value. |
| [web/src/components/MachinePolicyStudy.tsx](../web/src/components/MachinePolicyStudy.tsx) and [downtime-review.json](../web/src/lib/downtime-review.json) | The component displays the exploratory cutoff comparison. The generated JSON also contains the major-stop and output audit aggregates consumed by Methodology. |
| [web/src/lib/contracts.ts](../web/src/lib/contracts.ts) | Shared types for forecasts, snapshots, timelines, citations, outcomes and allowed IDs. |
| [web/src/lib/format.ts](../web/src/lib/format.ts) | Formats UTC dates, durations, percentages, units and names for presentation. |
| [web/src/lib/scenarios.ts](../web/src/lib/scenarios.ts) | Defines the five fictional timelines and `getScenario` lookup used by the separate simulation path. |

## Server files and routes

| File | Functions and boundaries |
| --- | --- |
| [web/src/server/store.ts](../web/src/server/store.ts) | `manifest` loads the export catalogue, `readAsset` checks a relative path and its SHA-256, and `readJson` caches a bounded set of decompressed shards. `replayInfo` projects public metadata. |
| [web/src/server/replay.ts](../web/src/server/replay.ts) | `replayContext` verifies the exact UTC origin and creates a machine allowlist. `exactOrigin` and `pastHours` enforce scope. `summarize` uses observed coverage, and `snapshot` builds the fleet and machine view. |
| [web/src/server/timeline.ts](../web/src/server/timeline.ts) | `clipFragments` merges daily pieces by interval ID, clips both ends, and hides the terminal end at the cutoff. `timeline` bounds dates, scope and pages. |
| [web/src/server/retrospective.ts](../web/src/server/retrospective.ts) | `retrospective` reads only the dedicated outcome store after explicit retrospective mode and origin validation. |
| [web/src/server/tools.ts](../web/src/server/tools.ts) | `readOnlyTools` binds summary, risk, explanation, alarms, event and model-card calls to a server-issued scope and five-call budget. Each result includes citeable provenance. |
| [web/src/server/copilot.ts](../web/src/server/copilot.ts) | `answerCopilot` routes historical or synthetic intent. `validateEvidence` checks all references and their scope. The optional planner selects an allowed view or sorts verified references. |
| [web/src/server/openrouter.ts](../web/src/server/openrouter.ts) | `openRouterOptions` supplies the opt-in free provider, bounded request and response formats, zero-price routing and local rate limits. |
| [web/src/server/http.ts](../web/src/server/http.ts) | `boundedJson` limits request bytes. `respond` returns bounded, safe error messages. `RateGate` bounds the process-local request rate. |
| [web/src/app/api/replay/route.ts](../web/src/app/api/replay/route.ts) | `GET` reads a snapshot for exact `at` and `machine` query parameters. |
| [web/src/app/api/timeline/route.ts](../web/src/app/api/timeline/route.ts) | `GET` validates time windows and pagination before serving past event rows. |
| [web/src/app/api/copilot/route.ts](../web/src/app/api/copilot/route.ts) | `POST` validates mode, origin, question, request origin and rate, then calls the briefing with the optional local provider configuration. |
| [web/src/app/api/retrospective/route.ts](../web/src/app/api/retrospective/route.ts) | `GET` explicitly requires retrospective mode before using the outcome reader. |
| [web/src/app/api/figure/[name]/route.ts](../web/src/app/api/figure/%5Bname%5D/route.ts) | `GET` serves a fixed list of checksummed report PNGs. |

## Configuration, verification and generated files

| File | Purpose |
| --- | --- |
| [AGENTS.md](../AGENTS.md) and [CODEX_START_PROMPT.md](../CODEX_START_PROMPT.md) | Repository constraints, acceptance gates and owner approvals. |
| [README.md](../README.md) and [.gitignore](../.gitignore) | Project entry point, setup and build commands, local output exclusions. |
| [requirements-gate-a.txt](../requirements-gate-a.txt) and [requirements-gate-b.txt](../requirements-gate-b.txt) | Pinned analytics dependencies. The Gate B runtime also supports the offline Gate C exporter. |
| [web/package.json](../web/package.json) and [web/package-lock.json](../web/package-lock.json) | Exact Node application dependencies and scripts. The lockfile records the resolved tree. |
| [web/.nvmrc](../web/.nvmrc), [web/tsconfig.json](../web/tsconfig.json) and [web/next.config.ts](../web/next.config.ts) | Node version, compiler settings and App Router tracing. |
| [web/playwright.config.ts](../web/playwright.config.ts) | Starts the local production build for browser smoke checks. |
| [tests/test_clock_pipeline.py](../tests/test_clock_pipeline.py) and [tests/test_gate_a_bundle.py](../tests/test_gate_a_bundle.py) | Exact UTC interval, leakage, cohort and source checks for Gate A. |
| [tests/gate_b/test_protocol.py](../tests/gate_b/test_protocol.py) and [tests/gate_b/test_run.py](../tests/gate_b/test_run.py) | Fold, model, threshold, held-out artifact and reproducibility checks for Gate B. |
| [tests/gate_c/test_export.py](../tests/gate_c/test_export.py) | Verifies exported shard hashes, all model rows, feature timing, partition formats and Gate B outcome parity. |
| [tests/studies/test_downtime_review.py](../tests/studies/test_downtime_review.py) | Tests strict 60-minute duration, unknown onset, incomplete future coverage and exclusion of ongoing stops at the origin. |
| [web/tests/replay.test.ts](../web/tests/replay.test.ts) | Exact origin, missing data, temporal invariance, bounded scope and outcome separation. |
| [web/tests/copilot.test.ts](../web/tests/copilot.test.ts) | Fixed question suite, evidence validation, mock provider behavior and rate bounds. |
| [web/tests/browser/replay.spec.ts](../web/tests/browser/replay.spec.ts) | Production-browser replay, mode isolation, citations, keyboard use, mobile width and screenshots. |

The `source/` Markdown and the two `data/raw/` CSVs are originals. The numbered documents 01–09 describe the project requirements. The [data card](10_DATA_CARD.md) and [feature contract](11_FEATURE_TARGETS.md) describe the implemented cohort. The Gate A, B and C reviews record measured results and scope. The [decision log](DECISIONS.md) records important alternatives.

The generated `data/processed/gate-a-v1/` holds the DuckDB database, Parquet inputs and QA. `data/processed/gate-b-v1/frozen/` holds the model and policy lock. Its `evaluation/` folder holds observed test results and model evidence. `web/replay-data/` holds only the selected assets for replay. `snapshots/` contains prior observed hours and exact origins, `events/` contains bounded raw-event projections, and `outcomes/` contains retrospective results. These file groups have a manifest with content checksums. Next compiles the browser and server into `web/.next/`.
