# Local case-study revision

The case-study name is **Operational Downtime Risk Forecasting & Industrial AI Copilot**. The model is a **short-horizon operational downtime risk forecasting model**. Its validated target is at least ten minutes of logged unplanned downtime in the next clock hour, including continuing stops.

**Downtime Risk** opens **Machine risk monitoring**. The case-study presentation describes a generic production dataset. Methodology includes a separate provenance link and summarizes the transformations. The original source and frozen analytics remain the references for reproduction.

## Production output during gaps

Both input files were checked by machine and UTC hour. The raw event log includes `po` counter snapshots. The published hourly extract includes state shares, transition measures and alarm fields but has no output-counter field.

| Audit result | Machine-hours |
| --- | ---: |
| Unobserved state hours | 31,154 |
| Raw `po` snapshot inside an unobserved hour | 0 |
| Matching hourly extract row | 0 |
| Higher `po` reading after the gap | 10,136 |
| Same `po` reading after the gap | 11,714 |
| Lower `po` reading after the gap | 9,304 |

The bracket comparisons repeat across hours inside the same gap. The 31,154 hours fall in 1,255 distinct bracketing gaps. For example, `s_5` at 06:00 UTC on 12 January 2020 has a preceding `po` reading of 21,582,261 and a following reading of 22,005,641. The snapshots are at 04:48:19 UTC on 12 January and 08:45:47 UTC on 20 January, shown to the second. The difference describes the bracket as a whole. The log cannot allocate it to that hour or verify good-unit output. An unobserved hour leaves activity and output unknown.

## Major unplanned stops in 24, 48 or 72 hours

For this study a **major unplanned stop** is a newly observed entry into the recorded unplanned downtime state that accumulates **strictly more than 60 minutes** in one contiguous stop episode. Touching downtime intervals are combined using the Gate A 1 ms timestamp tolerance. Only observed seconds accumulate. A scheduled stop or a series of shorter stops belongs to a different target. The hour threshold is a severity definition for this experiment. An operational threshold would ideally reflect the site's escalation and production-impact criteria.

For a forecast at `T`, consider starts in `[T, T+H)` and use at most one extra hour to confirm the duration. At `T`, the machine must satisfy the existing past-only eligibility rule and have a known prior state outside downtime. The retrospective label cohort requires every hour of the forecast and confirmation window to qualify under the existing coverage and overlap rules. Each window must end in its originating chronological partition. These rules keep an unqualified outcome unknown and separate this study from prediction features.

| Horizon | Evaluable train origins | Distinct first stops in train | Calibration positives / distinct first stops | Evaluable holdout origins | Holdout positives | Distinct first stops in holdout |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 24h | 4,044 | 18 | 7 / 1 | 1,871 | 68 | 12 |
| 48h | 1,425 | 10 | 7 / 1 | 702 | 34 | 3 |
| 72h | 530 | 5 | 0 / 0 | 209 | 17 | 1 |

A positive origin can share its first stop with many other origins. The archive contains 100 observed major-stop starts before filtering on forecast-origin and complete-window support. Under complete observation, 24 hours has the strongest support and is suitable for feasibility work. One calibration incident still makes probability calibration fragile. The 48- and 72-hour windows are too sparse for a credible calibrated alert policy here. These are label-support measurements. A longer-horizon model would need a new protocol, more observed independent incidents, and an untouched chronological evaluation period.

## Machine-specific alert cutoffs

This follow-up holds the selected model and calibrator fixed. In July–August 2021, choose each machine's cutoff for maximum recall at no more than 10 false alerts per 100 evaluable hours. A machine needs at least 100 labeled validation hours and 20 examples of each class for a local cutoff. `s_5` has 39 labeled hours and two positives, so it uses the shared cutoff. The candidate choices are computed before reading the stored holdout predictions and outcomes. The holdout had already been opened in Gate B, so this comparison is exploratory.

| Machine | Candidate cutoff | Test recall shared → candidate | Test false alerts / 100 shared → candidate |
| --- | ---: | ---: | ---: |
| s_1 | 31.70% | 44.2% → 41.6% | 8.98 → 8.43 |
| s_2 | 53.86% | 87.5% → 37.0% | 29.09 → 6.58 |
| s_3 | 28.37% | 27.5% → 33.3% | 6.17 → 7.18 |
| s_4 | 14.81% | 8.0% → 36.8% | 1.19 → 8.88 |
| s_5 | 30.80% | 5.6% → 5.6% | 0.57 → 0.57 |
| Fleet | Varies | 43.0% → 33.6% | 6.72 → 6.22 |

Across 7,199 evaluable hours, the candidates avoid 36 false alerts and flag 123 fewer positive hours. This trades lower workload on `s_2` for lower fleet recall. The active historical policy remains the shared frozen cutoff. Adopting new cutoffs would require a decision about the cost of missed stops and verification on new periods.

## Copilot and demonstration

The free OpenRouter adapter is opt-in on the local server. A user question with an ambiguous intent can be classified into one of five evidence views. For a question with a known intent, the provider can order the verified reference labels. The server validates the result and owns all tool arguments, evidence and rendered claims. Only the ambiguous question or short reference labels go to the provider. Raw event rows, full evidence, prediction values and retrospective outcomes stay in local storage. Synthetic scenarios use deterministic briefings.

The adapter sends at most one request per question to `openrouter/free`, with zero-price limits and a five-second deadline. It allows up to six attempts per minute and 40 per day in the local process. Quota exhaustion, timeouts, missing credentials and invalid plans use the deterministic briefing. For local configuration, see the [README instructions](../README.md#enable-openrouter-locally). Live provider verification requires a local key. Hosted provider access requires Gate D release review and shared controls. [OpenRouter free router](https://openrouter.ai/docs/guides/routing/routers/free-router) · [Provider routing options](https://openrouter.ai/docs/guides/routing/provider-selection)

Open **Guided Demo** to follow a forecast, inspect SHAP effects, ask Copilot, reveal the recorded outcome, visit a coverage gap, and compare alert workloads. The savings simulation in **Scenarios** uses separate assumptions. With 40 hours of monthly downtime, a 25% addressable share and a 40% recovery share, it calculates 4 simulated recovered hours. At SGD 500 per hour and SGD 750 of monthly response cost, the illustrative net value is SGD 1,250. All five values, including the assumed recovery share, are editable.

## Reproduce the review

Run from the repository root using the pinned Gate B Python environment. The study reads the reviewed Gate A and B bundles and writes only the redirected comparison file.

```bash
python -m analytics.studies.downtime_review > data/processed/downtime-review-rerun.json
cmp data/processed/downtime-review-rerun.json web/src/lib/downtime-review.json
python -m unittest discover -s tests/studies -v
```

The [aggregate results](../web/src/lib/downtime-review.json) feed the Methodology and Validation pages. The [file guide](16_FILE_GUIDE.md) maps the study, walkthrough, simulator and provider to their source files. The [app setup](../README.md#run-the-gate-c-replay) includes the local build and browser commands.

## Local verification

- The three original source hashes matched the Gate A audit. The study rebuilt byte for byte from the reviewed bundles.
- The final Next.js production build passed TypeScript checking and lint. All 37 Node tests and six Chromium tests passed. Browser checks covered the renamed monitoring view, evidence links, missing-hour behavior, the new walkthrough, calculation changes and mobile width.
- All 14 Gate A, 11 Gate B, four export and one study boundary tests passed. The export trace checks still isolate the outcome shards to the retrospective endpoint.
- The OpenRouter adapter passed with mocked responses, including quota and invalid plans. Live inference and hosted release remain pending. The browser suite used an authorized loopback listener after the restricted sandbox denied the initial bind.
