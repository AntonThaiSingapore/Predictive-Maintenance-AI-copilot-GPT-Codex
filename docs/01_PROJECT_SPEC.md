# 01 | Product and project specification

**Owner:** Anton Thai · **Stage:** implementation brief · **Version:** 1.0

## 1. Product definition
Public portfolio case study for food and beverage packaging operations. The case study uses real historical packaging-machine operational logs and a separate synthetic demonstration mode. It demonstrates industrial data engineering, supervised learning, unsupervised learning, explainable ML, AI tool orchestration, and maintenance decision support. It is not a production predictive maintenance system.

Primary user story: As a maintenance engineer viewing a replay at time T, I can identify an equipment risk of at least ten minutes of unplanned downtime in [T,T+1h), understand the recent evidence, and prioritize a human inspection without confusing an operational stop with confirmed equipment damage.

Secondary stories: As a production manager, I can compare machine state distributions and top alarm burdens; as a reviewer, I can reproduce evaluation and see limitations; as an engineer, I can ask an AI Copilot to summarize an alarm pattern without invented OEM meanings.

## 2. Scope and priorities
| Priority | Deliverable | Definition |
| --- | --- | --- |
| Must | Verified data pipeline | Clock-hour reconstruction, QA, DuckDB, auditable features/targets |
| Must | Forecast | One-hour binary downtime burden, baselines and candidate model |
| Must | Explainability | Per-machine evaluation, calibration, permutation importance, local SHAP for chosen model |
| Must | Replay | Held-out predictions, observed evidence with as-of controls, distinct retrospective mode |
| Must | Copilot | Read-only tool-calling agent, grounded answers, clear non-LLM fallback |
| Must | Portfolio | Responsive site, source citation, methodology, reproducibility and measured results |
| Should | Anomaly score | Isolation Forest, separate from probability; no ground-truth anomaly accuracy claim |
| Should | Synthetic cases | Distinct scenario namespace, illustrative explanations only |
| Could | Extended horizons | 2/4-hour burden forecasts after baseline passes; new target validation |
| Could | Additional agents | Separate evidence and review agents only if evaluation demonstrates benefit |
| Out | RUL/component diagnosis | No work order, replacement, run-to-failure or component ground truth |
| Out | Live factory connection | No live telemetry, automated intervention, scheduling or OEM fault dictionary |

## 3. Industrial KPIs and business value
Use observed clock-hour downtime minutes and share of known time, production/performance-loss minutes, idle and scheduled downtime, alarm starts, contiguous downtime episodes, and observation coverage. Define denominators in tooltips. Any mean stop duration is not MTTR; a stop is not a proven mechanical failure. Do not report true MTBF, OEE, scrap or lost cartons without valid production/quality denominators. A hypothetical cost scenario may show illustrative avoided downtime only with explicit user-entered cost, effectiveness assumptions, and no ROI claim.

## 4. User flow
1. Open a fleet view showing dataset provenance, historical timestamp and coverage.
2. Select a machine and replay origin T. See risk, threshold decision, latest observed history, quality status and data age.
3. Drill into recent events or past completed hours; see alarm frequency and duration separately.
4. Inspect explanation; ask the Copilot for evidence and what to verify.
5. Optionally reveal realized next-hour outcome in retrospective evaluation view. This outcome must not leak into the predictive Copilot context.
6. Explore method and holdout results, or switch explicitly to a synthetic example.

## 5. Staged build and review
| Gate | Work | Approval/output |
| --- | --- | --- |
| A | Inspect workspace and inputs; profile data, reconcile, construct labels; no UI | Data card, QA report, split/class counts, test results; owner accepts before model build |
| B | Fit baselines/candidates, calibrate, choose threshold; evaluate locked test | Model card, experiment log, metrics, explanations, go/no-go; owner accepts |
| C | Build dashboard, artifact contract, Copilot, simulated cases | Local working app, deterministic/LLM tests, screenshots; owner accepts |
| D | Prepare GitHub and Vercel preview | Clean build, security/license and bundle checks; ask before external writes/paid services |
| E | After explicit release approval | Production deployment and portfolio link, smoke tests, rollback reference |

No gate requires inventing missing data. If a model fails the utility gate, publish a transparent retrospective benchmark and anomaly/evidence explorer rather than promising effective warnings. Decide with owner before calling it a predictive release.

## 6. Design language
Professional industrial analytics aesthetic: restrained navy/charcoal and light neutral background, high-contrast charts, amber for elevated risk and red for alert only, not as sole indicators. Use concise copy, tooltips, UTC labels, responsive layout, keyboard navigation, empty/loading/error states and readable mobile charts. Match existing antonthai.dev brand after inspecting its repository. Do not alter existing portfolio without explicit approval.
