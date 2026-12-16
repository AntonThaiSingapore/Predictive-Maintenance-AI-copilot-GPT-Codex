# Operational Downtime Risk Forecasting & Industrial AI Copilot

**Industrial equipment reliability · Time-aware machine learning · Explainable AI · Agentic decision support**

**Author:** Anton Thai  
**Portfolio:** https://antonthai.dev  
**Status** · The historical monitoring app runs locally with an evidence-grounded Copilot. The frozen logistic model passed the fleet-level historical benchmark. Release work awaits Gate D approval.

## Case study summary
This independent portfolio case study explores whether historical packaging-machine state and alarm logs can support early warnings of operational downtime. The Python and DuckDB pipeline verifies the source, reconstructs UTC machine hours and produces a chronological evaluation cohort. The Next.js app presents frozen holdout predictions, observed evidence and an evidence-grounded Industrial AI Copilot briefing.

The project uses a generic production dataset from five industrial packaging machines observed during 2020–2022. The app replays held-out historical conditions and presents evidence for human maintenance triage.

A machine does not necessarily change directly from normal operation to major breakdown. It may first experience repeated short stops, abnormal operating patterns or performance deterioration. This model attempts to learn these relationships statistically. The model is best described as a **short-horizon operational downtime risk forecasting model**. Its measured target is at least ten minutes of logged unplanned downtime in the next clock hour.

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
| Original source notes | Supplied documentation | Equipment context and field descriptions checked against the data audit |

Gate A reconstructed 76,779 machine-hours, including 31,154 with no observations. Of 29,078 origins eligible from past evidence, 28,312 have evaluable next-hour outcomes and 5,525 meet the ten-minute threshold (19.51%). Quarantining the actual overlap portions restores two negative origins relative to the preliminary audit. The published hourly state fractions match start-hour attribution for every row and are used for reconciliation. See the [data card](docs/10_DATA_CARD.md) and [Gate A review](docs/12_GATE_A_REVIEW.md).

None of the 31,154 unobserved machine-hours contains a raw output-counter snapshot or a matching hourly extract row. Counter readings may change between the observations on either side of a gap. The machine's activity and production within each missing hour remain unknown. [Output audit and longer-horizon feasibility](docs/19_DOWNTIME_REVIEW.md#production-output-during-gaps)

## Solution architecture
1. Local analytical pipeline: immutable CSV → DuckDB → quality controls → clock-hour features and future targets.
2. Local ML compares prevalence, persistence, regularized logistic and XGBoost. Isolation Forest produces a separate unusualness score.
3. Held-out explainability includes grouped permutation importance, local linear SHAP and machine-level evidence.
4. The Next.js historical replay serves versioned offline artifacts through bounded routes. The model runs offline in Python.
5. The Copilot uses server-side read-only tools for evidence briefings. An optional free OpenRouter planner can select a permitted view or order verified references. The server writes the cited claims. Retrospective outcomes and fictional scenarios have distinct modes.

## Local application
- **Downtime Risk** opens **Machine risk monitoring** with coverage, risk and alert status by machine at a common UTC origin.
- Equipment investigation: timeline, alarm Pareto, recent transitions and raw event drill-down.
- Prediction and explanation: one-hour risk, threshold, data quality, contributing features and forecast origin.
- Industrial AI Copilot: historical context, evidence, hypotheses and safe next steps.
- Model validation includes an exploratory comparison of shared and machine-specific cutoffs on the same frozen probabilities.
- **Guided Demo** links to a scored forecast, its SHAP drivers, cited Copilot evidence, the observed outcome and a real coverage gap.
- **Scenarios** contains fictional operating patterns and an interactive downtime savings simulation with editable assumptions.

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

Run the commands from the repository root. CSVs default to `data/raw/`. For files elsewhere, pass `--raw <path>` and `--published <path>` to `analytics.gate_a`. For an independent rebuild, use a fresh output directory and the test command from the [Gate A review](docs/12_GATE_A_REVIEW.md#deliverables-and-exact-run-steps).

The default local bundle lives in `data/processed/gate-a-v1/` and includes a DuckDB database, typed Parquet, `QA.md`, `EDA.md`, `split_counts.csv`, the coverage and other EDA figures, and a checksummed `manifest.json`. The two CSVs predate Gate A in the initial Git commit. The current ignore rule protects future untracked inputs and derivatives. See the [workspace decision](docs/DECISIONS.md#workspace-and-source-control) before release.

### Fit and evaluate Gate B

Use the approved Gate A bundle and the [pinned Gate B dependencies](requirements-gate-b.txt). The reference run trained on CPU with Python 3.11.14, scikit-learn 1.9.1 and XGBoost 3.2.0. The Linux XGBoost wheel includes its upstream NCCL dependency. Training and prediction explicitly use CPU.

**Linux or macOS shell**

```bash
.venv/bin/python -m pip install -r requirements-gate-b.txt
.venv/bin/python -m analytics.gate_b fit
.venv/bin/python -m analytics.gate_b evaluate
.venv/bin/python -m unittest discover -s tests/gate_b -v
```

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-gate-b.txt
.\.venv\Scripts\python.exe -m analytics.gate_b fit
.\.venv\Scripts\python.exe -m analytics.gate_b evaluate
.\.venv\Scripts\python.exe -m unittest discover -s tests/gate_b -v
```

The fit phase writes `data/processed/gate-b-v1/frozen/lock.json` and freezes the model, calibrator and validation cutoff. The evaluation phase verifies their hashes before opening the test period and produces an independent `test_access.jsonl`. Use the same fresh `--output` path for both phases to reproduce a completed run. The [Gate B review](docs/14_GATE_B_REVIEW.md#deliverables-and-run-steps) gives the commands to test a custom output or compare builds.

### Run the Gate C replay

Install Node.js 22.24.0 and use the pinned Gate B Python environment. The export verifies the existing Gate A and Gate B manifests. It does not fit a model. The `web/replay-data/` bundle contains all 7,426 eligible test forecasts and their scoped evidence. Use the existing bundle if it has already been generated. A rebuild takes a fresh `--output` directory.

**Linux or macOS shell from the repository root**

```bash
.venv/bin/python -m analytics.gate_c
cd web
npm ci
npm run dev
```

**Windows PowerShell from the repository root**

```powershell
.\.venv\Scripts\python.exe -m analytics.gate_c
Set-Location web
npm ci
npm run dev
```

Open `http://127.0.0.1:3000`. The default view is `s_2` on 18 September 2021 at 12:00 UTC. The Copilot works in deterministic evidence mode with no account setup or provider credentials. Choose **Guided Demo** to follow the example.

With the reviewed export and production build already present in this Linux workspace, start them from the repository root.

```bash
PATH="$PWD/data/processed/.node/bin:$PATH" npm --prefix web run start
```

### Enable OpenRouter locally

Copy [the example configuration](web/.env.example) to the ignored `web/.env.local` file. Set `COPILOT_OPENROUTER_ENABLED=true` and enter your OpenRouter key as `OPENROUTER_API_KEY` in that file. Restart the local server. Free calls use `openrouter/free` with a zero-price cap and one request per question. If enabled, an ambiguous question can be sent to OpenRouter for routing. Historical records, forecast values and full evidence stay on the server. The deterministic briefing handles missing credentials, quota, timeout or invalid responses. [Provider and test details](docs/19_DOWNTIME_REVIEW.md#copilot-and-demonstration)

For a production-mode check, run these commands from `web/`. Install Chromium once with `npx playwright install chromium`. An existing binary can be reused as described in the [Gate C review](docs/15_GATE_C_REVIEW.md#reproduce-locally).

```bash
npm run lint
npm run typecheck
npm run test
npm run build
npm run test:browser
```

The [Gate C review](docs/15_GATE_C_REVIEW.md) records local checks and screenshots. The [file guide](docs/16_FILE_GUIDE.md) maps source files and functions. The [learner walkthrough](docs/17_LEARNER_GUIDE.md) follows one hour from the raw files through the Copilot.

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
| docs/13_GATE_B_PROTOCOL.md | Prespecified training, calibration, threshold and test protocol |
| docs/14_GATE_B_REVIEW.md | Gate B results, model and artifact links, acceptance checks |
| docs/15_GATE_C_REVIEW.md | Replay, test results, screenshots and approval decision |
| docs/16_FILE_GUIDE.md | File-by-file responsibilities and key functions |
| docs/17_LEARNER_GUIDE.md | Step-by-step introduction using a real replay origin |
| docs/18_COPILOT_EVALUATION.md | Fixed question suite, scope checks and fallback results |
| docs/19_DOWNTIME_REVIEW.md | Gap output audit, longer-horizon feasibility, alert-policy comparison and demo guide |
| docs/DECISIONS.md | Engineering decisions and open owner reviews |
| source/ | Original user-supplied specification |

## Dataset provenance

The replay uses transformed intervals, UTC clock-hour features and labels. The source record and transformation details are available through the [data card](docs/10_DATA_CARD.md#attribution).

## Results and limitations
On the 7,199-origin locked test, logistic regression achieved **0.479 average precision**, **0.1240 Brier score**, and **43.0% recall** at **6.72 false alerts per 100 evaluable hours**. Prevalence and persistence reached AP 0.183 and 0.380. Machine `s_2` had 29.09 false alerts per 100 at the same cutoff. The fleet-level pass supports experimental historical replay with machine-level results shown. [Experiment report](data/processed/gate-b-v1/evaluation/EXPERIMENT.md) · [Model card](data/processed/gate-b-v1/evaluation/MODEL_CARD.md)

The owner approved the event-at-start assumption for the replay. Reporting latency remains unknown. Checking completed intervals alone retained 615 of 29,078 past-eligible origins in Gate A, so model results depend on the assumed evidence timing. The source lacks verified maintenance work orders, component failure labels and sensor traces such as vibration or temperature. Gate B reports performance on logged next-hour downtime burden and separates the Isolation Forest score from predicted probability.
