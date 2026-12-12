# 03 | Data engineering and time-aware feature contract

## 1. Storage and lineage
Use Python, pandas or Polars, SQL and local DuckDB; Parquet for typed intermediate data. Keep original CSVs read-only under data/raw, record hashes, schemas, ingest date and pipeline version. Use reproducible environment and commands documented by Codex. DuckDB is the local analytical store, not a mandatory deployed database. Suggested logical tables:

| Table | Grain / primary key | Purpose |
| --- | --- | --- |
| raw_intervals | machine, numeric start (stable row ID) | Original fields, UTC start/end, audit flags |
| published_hours | machine, hour start | Original 164-column file, comparison only |
| hourly_observed | machine, clock_hour_start | Clipped state seconds, coverage and evidence features |
| hourly_alarm_summary | machine, hour, alarm code | Starts, observed seconds, event counts with distinct definitions |
| prediction_origins | machine, prediction_origin | Eligibility, past-only feature vector, coverage flags |
| labeled_origins | machine, prediction_origin, horizon, label_version | Future downtime, label availability and split |
| predictions | machine, prediction_origin, model_version | Calibrated risk, threshold, decision, data quality, split |
| explanation_evidence | prediction ID, rank | Feature, observed value, contribution, reference baseline |
| simulation_cases | scenario ID | Independent synthetic data; no join into real pipeline |

## 2. Input contracts
Raw fields: interval_start (UTC), equipment_ID (categorical), alarm (opaque string), type (five-state enum), start/end (epoch seconds), elapsed (milliseconds), pi/po (package counts with unresolved counter semantics), speed (packages/hour). Use numeric endpoints for overlap arithmetic; verify text timestamp agreement. Preserve original names and units; use readable aliases in derived tables. No global row drops, blind interpolation or missing-as-zero conversion.
Published keys: interval_start, equipment_ID. Five state fractions, #changes, 25 state-pair counts, count_sum and 130 A_ columns. Discover rather than hardcode order. Preserve null pattern and explain selection bias; use for comparison charts only.

## 3. Time reconstruction
1. Parse UTC, sort per machine by numeric start, validate all fields and state codes. Use milliseconds or higher precision to avoid rounding-induced false gaps.
2. Mark overlaps using the maximum preceding end, not merely the adjacent end; quarantine every clock hour touched by overlap portions. Flag inconsistent durations >2 ms, invalid intervals, and any gaps.
3. Split valid intervals at each UTC clock-hour boundary. Clip contribution to intersection of [start,end) and the hour. Never allocate full elapsed to the starting hour. Track coverage as union of valid interval intersections and verify state totals; do not double count. Use 1-second missing-coverage tolerance for the baseline with explicit coverage flag; do not impute even the missing second. Generate explicit empty hours between each machine's observed endpoints or a gap-aware sparse table with equivalent semantics. Never invent states in gaps.
4. Record state seconds, coverage seconds, share of known time, quality flag, state transition counts and alarm starts. For transitions, count only observed contiguous transitions (use ≤1 ms adjacency tolerance after precision checks); avoid treating gaps as transitions. Count an alarm start when the code activates or changes from a different code; use prior observed state only, mark first/after-gap active alarm as left-censored rather than definite start. Distinguish interval-row count from alarm activation count.
5. Validate counts against audit and hand-check examples crossing boundaries, gaps, overlaps and month/year boundaries. Note any stricter handling and resulting attrition.
6. Record actual vs assumed feature availability. Treat state changes as observed at start and state durations as accrued up to the prediction origin; never use the eventual end/duration of an interval still ongoing. In real telemetry this requires event-at-start availability; the source does not establish logging latency. If that assumption cannot be demonstrated, label the replay as idealized and add a completed-interval-only sensitivity experiment.

## 4. Prediction origin and target
At each clock boundary T for a machine:
- Live/replay eligibility: previous clock hour is coverage-qualified and production + performance_loss ≥600 seconds. No future state is used to select an alert.
- Primary outcome: in [T,T+1h), downtime seconds ≥600 → positive, otherwise negative, provided the entire target hour is coverage-qualified. Unknown if not. Future coverage only determines evaluability. Do not emit a zero label for missing future observations.
- Primary forecast is burden (including ongoing downtime). Optional sensitivity: subset of origins known not to be in downtime at T using past-only state, then define a new downtime episode onset with a documented contiguous transition and minimum event duration; handle right censoring and report separately.
- Optional 2/4-hour target: forecast cumulative downtime minutes or a separately approved binary threshold across every consecutive covered target hour; do not reuse primary label or next-row shifting. Purge all labels straddling split boundaries by horizon.
- Do not use future eligibility, future production, future schedules not known at T, future alarm activations or label availability as features.

## 5. Feature engineering
| Family | Past-only examples | Industrial rationale |
| --- | --- | --- |
| State utilization | Previous-hour state seconds and fractions of known time | Recent instability, operating context |
| Stops | Contiguous downtime entries, repeated stop count, max observed stop-so-far, time since last observed entry | Persistent or repeated disruptions |
| Alarm load | Previous-hour distinct codes, counts by activation, total active alarm seconds, top-code counts, recent recurrence | Recurring warning patterns |
| State transitions | production→downtime, downtime→production, performance_loss→downtime; normalized by observed time | Micro-stop/recovery volatility |
| Trends | Lags 1/2/3h, trailing 3/6/24 clock hours: means, sums, variability, changes, EWMA | Change in machine behavior |
| Context/quality | Coverage, number of valid lookback hours, time since last observation, known current state | Confidence and missing history |
| Optional speed | Time-weighted speed for completed intervals or verified start-observed speed | Throughput degradation; exclude unless availability known |

Build a compact core model before high-dimensional per-code features. Optional alarm vocabulary learned on training only, unseen bucket for new codes, frequency threshold and documented mapping. Separate unknown from observed zero. Use no pi/po-based production, rejects or yield features until counter meaning, resets and observation timing are verified. Machine ID one-hot is a candidate; compare with without-ID model for memorization/transfer. Optional time-of-day/day-of-week encode cyclically only if UTC calendar is defensible; avoid local shift assumptions.

Lags and windows must use exact machine/time joins. Rolling history is strictly before T, may use known prior split history, and must report valid-hour count and coverage. Do not bridge missing hours by forward fill. For incomplete 3/6/24h histories, retain missing/coverage flags or omit optional feature; do not silently change cohort. Imputation, scaling, rare-category grouping and feature selection fit on training only. Use trailing aggregates, not centered smoothing or full-fleet future statistics.

## 6. Leakage audit and reproducibility
Assert max feature evidence timestamp ≤ T and observed interval contribution stops at T; append future rows and verify past features/predictions/evidence unchanged. For any interval spanning T, change its future end and verify accrued feature at T unchanged. Use per-machine time keys. Hold out chronological periods; save split manifest, raw hashes, parameters, counts and versioned transformations. Log rejected buckets with reasons. Make QA report reproducible from a fresh workspace. Never silently backfill from published aggregates.
