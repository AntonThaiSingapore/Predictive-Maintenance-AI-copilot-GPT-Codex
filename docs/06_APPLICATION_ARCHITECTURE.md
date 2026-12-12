# 06 | Application architecture and UI contract

## 1. Recommended stack
| Layer | Recommendation |
| --- | --- |
| Local analytics | Python, pandas/Polars, DuckDB, Parquet, scikit-learn, LightGBM or XGBoost, SHAP |
| Web | Next.js, TypeScript, React, accessible charting (e.g. Recharts) |
| API | Next.js server routes with typed input validation; no public arbitrary query endpoint |
| Copilot | Vercel AI SDK or equivalent server-side tool calling; provider/model chosen after owner approves key and spend |
| Deployment | GitHub + Vercel; offline artifacts, no database subscription by default |

Check existing portfolio conventions before choosing exact versions. Keep analytics and web app separable (suggested folders: analytics, data/raw, data/processed, artifacts, web, docs, tests, source). If existing workspace is a monorepo, preserve its layout and map these responsibilities. Do not create an additional app or modify root config until repository decision is confirmed.

## 2. Data flow
Local CSV → immutable ingest → DuckDB/Parquet → validated hourly features/labels → train/validate/test → versioned predictions, explanations and model card → export compact JSON replay artifacts → Next.js/Vercel app and read-only Copilot routes.

Training, raw CSV processing and SHAP calculation happen locally. For the MVP, predictions and explanations are precomputed on holdout origins; no request-time Python model or database is needed. UI truthfully labels historical replay, timestamp and split; no pretend live API. Local analytical data remains separate from exported artifacts.

## 3. Export and serving contracts
Use a release manifest with schema/data/model version, source attribution, split bounds, target definition, threshold, generated-at UTC, file checksums, availability index and artifact sizes. Publish only public licensed derived data needed for replay. Partition by machine and UTC day/month, indexed by origin; serve bounded chart series and evidence. Suggested contracts (all explicit units, nullable unknowns):
- Fleet summary: machine, observation range, covered hours, observed state seconds, alert counts, eligible/evaluable origins.
- Risk record: machine, origin, horizon_seconds, probability, threshold, alert, eligibility, quality, split, model version, explanation ID.
- Feature contribution: feature key/name, value/unit, contribution, scale, direction, baseline, evidence ID.
- Timeline: interval ID, state, alarm, observed start/end within requested scope, observed seconds, ongoing flag, coverage.
- Outcome: actual next-hour downtime seconds, label, observed coverage, origin, separate retrospective access.
- Evaluation: partition, model, cohort, metrics, counts, uncertainty, calibration bins, threshold.
- Synthetic: scenario ID, fictional mode, evidence summary, illustrative risk if any, assumptions.

Design export so predictive evidence never includes future information: server filters and clips timestamp/elapsed; ongoing interval ends are null/hidden past cutoff. Separate outcome assets and predictive API, even though public historical data is not secret. Limit server bundle by packaging compact partitioned read-only assets; verify Next.js output tracing and deployed file access. Prefer static delivery for charts/public files and bounded server reads for Copilot evidence. If bundle/performance limits prevent full event export, retain local full analysis, deploy selected real test replay periods with explicit coverage disclosure, or propose object storage with cost approval. No paid DB/Redis requirement for MVP. Rate-limiting must be reliable for public paid LLM use; if no approved durable limiter, keep live generation disabled or protected and show deterministic summary.

## 4. Pages
| Page | Key components |
| --- | --- |
| Overview | Problem statement, data provenance, five machine cards, historical UTC, coverage, observed downtime, portfolio link |
| Fleet | As-of date picker, available machines, risk ranking, missing/abstain state, time series and alarm Pareto |
| Machine detail | Past-hour state timeline, alarm frequency vs duration, transition chart, historical quality flags, drill-down |
| Forecast and explanation | Risk card, threshold, history, local contributions, “what the model knows” and uncertainty |
| Copilot | Context-bound chat, evidence chips, mode status, fallback, example questions |
| Validation | PR/ROC, calibration, confusion matrix, baseline comparisons, per-machine metrics and limitations |
| Scenarios | Separate synthetic sandbox, mode badge, assumptions |
| About/methodology | Data license, source, technical approach, measured results, no-live-data disclaimer |

Can combine pages into accessible tabs/routes to avoid overbuilding. Use machine-specific available origin selection; if a selected fleet origin is missing for a machine, do not silently substitute a future or older score. Show an explicitly timestamped last-known score only if user chooses and distinguish stale from current. No invented default KPI or future outcome in predictive view.

## 5. Security, usability and performance
Validate requests with typed schemas, fixed IDs, allowed times and bounded payloads; no dynamic file traversal. Keep API secrets in server environment, redact logs, never expose key to browser. Use server budget guards, provider timeouts, output limits, CSP/security headers appropriate to app, safe Markdown rendering and no raw untrusted HTML. No account or personal data needed; do not persist chat by default. Ensure keyboard navigation, accessible labels, chart alternatives and small-screen responsiveness. Local build and deployed preview smoke tests must verify asset loading, cold-start latency, citation resolution and fallback.
