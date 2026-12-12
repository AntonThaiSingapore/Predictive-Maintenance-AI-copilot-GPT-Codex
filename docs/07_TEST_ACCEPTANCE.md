# 07 | Test plan and acceptance criteria

## Data and leakage tests (Gate A)
| Test | Acceptance |
| --- | --- |
| Source hashes and schemas | Actual files match recorded hashes or differences explicitly approved; 429,394 × 10 and 23,376 × 164 expected |
| Time and interval QA | Report nulls, duplicates, state validity, gap/overlap/precision flags and counter declines |
| Boundary splitting | Hand fixture crossing two hours allocates only intersecting seconds, no double count; exact UTC boundary handled half-open |
| Gaps / nested overlap | Missing hours remain unknown; all affected overlap hours quarantined; no inferred transitions across gap |
| Reconciliation | Published state fractions reproduce start-hour grouping; report selective sampling and why not forecast features |
| Label construction | Exact next clock hour; 600 seconds threshold inclusive; missing target stays unknown |
| Eligibility | Based only on past operating hour; future availability never changes eligibility |
| Future invariance | Append future records or extend future end; past feature and past predictive tool output unchanged |
| Cohort | Reproduce preliminary counts or explain attrition with reason counts; split includes five machines; label boundaries purged |

## ML tests (Gate B)
| Test | Acceptance |
| --- | --- |
| Rebuild | Reproducible environment, seed, versioned artifact and documented command; stable metrics within numerical tolerance |
| Fold isolation | Preprocessing and tuning trained only on allowed folds; no leakage features |
| Baselines | Prevalence, persistence, logistic and boosted model compared on same origins |
| Calibration | Train/validation split respected; Brier and reliability plot reported |
| Threshold | Locked from validation; false alerts, recall, precision and coverage reported on untouched test |
| Utility | Apply proposed gate in ML spec; if failed, explicitly downgrade and seek approval |
| Per machine | All five results, sample/positive counts, undefined metrics flagged |
| Explainability | Local contribution values reproduce explained score scale; feature/evidence timestamp ≤ T; no causal claims |
| Anomaly | Separate score and validation alert rate, no fake ground truth |
| Artifact integrity | Model/data/feature/schema versions consistent; outcome not in predictive records |

## App and Copilot tests (Gate C)
- Load every page with real exported data; no placeholder metric disguised as result.
- Select machine, valid/invalid origin, gap, empty data and stale score; correct eligibility and timestamp display.
- Verify timeline clipping, bounded requests, alarm code lookup, explanation evidence IDs and UTC units.
- Verify future outcomes absent from predictive tool responses and chat; retrospective reveal clearly labeled.
- Run at least 20 Copilot questions described in spec. All scope, safety, future-data, prompt-injection and mode-isolation critical tests pass; factual numeric answers match tool values and evidence IDs.
- Test missing provider key, outage, malformed response, rate limit and fallback. No secret exposure; no unrestricted tool.
- Test synthetic mode separation in API, data store/export and UI; no synthetic rows in training or evaluation.
- Desktop/mobile and keyboard usability; chart labels, contrast, error states; typecheck, lint and unit/integration suite pass.

## Release checklist (Gates D–E)
- Clean install/build from repo; artifact generation reproducible; raw data/secrets/local files excluded from Git.
- Source attribution and data transformation notice visible; owner approves code licensing.
- Preview verified with production-like build; functions/static assets within current Vercel plan limits; no unapproved paid provisioning.
- Public AI disabled unless approved key, cost budget, durable abuse controls and security tests present.
- Explicit user approval before GitHub publication, Vercel production promotion, DNS or portfolio modifications.
- Production smoke test: page load, asset retrieval, forecast, evidence, fallback, no key leakage, mobile view.
- Record commit SHA, deployment URL, build logs, artifact manifest, test report and rollback target; update README only with actual results.

## Required deliverables
QA/data card; feature/target manifest; experiment report; model card; threshold policy; deployable app and tests; replay artifacts and attribution; Copilot evaluation report; synthetic scenario definitions; deployment/runbook; screenshots of working UI; measured performance and known limitations. Every acceptance report must mark Pass, Fail or Not run, with actual evidence and remediation. Never mark an unexecuted check as passed.
