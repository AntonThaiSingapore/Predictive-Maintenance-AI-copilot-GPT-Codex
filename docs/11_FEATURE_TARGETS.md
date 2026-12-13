# Gate A feature and target contract

- **Pipeline** · `gate-a-v1`
- **Label** · `next-hour-downtime-600s-v1`
- **Clock** · UTC throughout, including timestamp fields stored by convention without an offset

## Clock reconstruction and evidence

Numeric endpoints use exact 100 ns ticks. Each interval contributes the intersection of `[start,end)` with a UTC clock hour. Union coverage counts every instant once. States are usable for partial and qualified hours with no overlap. The pipeline quarantines an hour if two distinct intervals overlap within that hour. An empty bucket has zero coverage and unknown state. A coverage-qualified hour has at least 3,599 seconds and no overlap. Allowed missing time remains unknown.

The last observed endpoint for an hour is clipped at its right boundary. A transition requires a usable predecessor within 1 ms and a state change. An active alarm start requires an observed code change from a contiguous predecessor. The active-code set excludes the `A_000` sentinel. A first or post-gap activation is left-censored, with its observed duration reported separately from definitive starts.

| Relation | Key | Use |
| --- | --- | --- |
| `raw_intervals` | `equipment_ID`, `start_tick` | Local archive with original fields, endpoint QA and stable `interval_id` |
| `published_hours` | `equipment_ID`, `interval_start` | Local archive for EDA only |
| `hourly_observed` | `equipment_ID`, `clock_hour_start` | Dense grid with union coverage, states and event counts |
| `hourly_alarm_summary` | machine, hour, code | Observed activations, left-censored starts, row intersections, active and downtime seconds |
| `hourly_transition_summary` | machine, hour, state pair | Observed state changes |
| `prediction_origins` | `equipment_ID`, `prediction_origin` | Past-only inputs and replay eligibility |
| `labeled_origins` | machine, origin, label version, horizon | Retrospective outcome, availability and chronological split |
| `availability_sensitivity` | machine, origin | Completed-interval eligibility experiment within the primary eligible cohort |
| `hourly_reconciliation` | machine, published hour | Published start-hour attribution versus wall-clock evidence |

## Prediction features

An origin `T` follows each reconstructed clock hour in a machine's own span. Lookback bounds end at `T`. `state_before_origin` is the left-limit state when a usable interval reaches `T`. State and alarm updates timestamped at `T` belong to the following hour. The prediction table contains the same feature and eligibility columns whether the next hour is known or unknown.

| Family and fields | Availability and rationale |
| --- | --- |
| `*_seconds_1h` for the five states and `*_share_known_1h` | Clipped duration in `[T−1h,T)` and fraction of usable covered seconds. Separates recent productive time, long stops and scheduled inactivity. |
| `alarm_starts_1h`, `distinct_active_alarms_1h`, `active_alarm_seconds_1h`, `left_censored_alarms_1h` | Starts and exposure describe different behaviors. Opaque code counts can indicate recurrence without assuming a component meaning. |
| `downtime_entries_1h`, `max_stop_seconds_1h`, `last_stop_entry_age_seconds` | Observed contiguous entries, the longest contiguous stop contribution within the hour, and age of the latest confirmed entry in available history. Gaps can leave entry time unknown. |
| `*_to_*_1h`, `transitions_per_observed_hour_1h` | Directional counts for production to downtime, performance loss to downtime and downtime to production, with an overall change rate scaled to covered time. |
| `downtime_seconds_2h`, `downtime_seconds_3h`, `quality_2h`, `quality_3h`, `downtime_change_seconds` | Exact same-machine UTC joins. A lag duration requires a qualified hour at that offset. The change requires both latest and immediately preceding durations. |
| `mean_downtime_seconds_{3,6,24}h`, `stddev_downtime_seconds_6h`, `alarm_starts_{3,6,24}h` | Trailing mean, population standard deviation and sums over qualified constituent hours. With no qualified hours the aggregate is unknown. |
| `qualified_hours_{3,6,24}h`, `observed_fraction_{3,6,24}h` | Valid-hour count and fraction of each full window with usable observations. The fraction includes partial non-overlap coverage. Empty and pre-span time contribute zero coverage. |
| `coverage_seconds_1h`, `state_before_origin`, `observation_age_seconds`, `max_feature_evidence_at` | Previous-hour union coverage, last state when known up to `T`, age of the latest usable observation and latest contributing observed instant. Coverage evidence includes overlap flags. |

`eligibility_status` gives the first disqualifying past-hour condition. The origin, eligibility and timestamp fields are context. Days of the week, machine ID encoding, per-code vocabulary, counter-derived values and archived speed are outside the core feature set. Gate B can compare compact feature groups and fit preprocessing using chronological training data only.

## Eligibility and labels

- Eligible at `T` when `[T−1h,T)` is coverage-qualified and production plus performance loss is at least 600 seconds.
- The label uses `[T,T+1h)` for the same machine. It is `1` at or above 600 downtime seconds and `0` below that threshold, when the target hour qualifies. Otherwise the label and reported next-hour downtime are null.
- `target_quality` records why an outcome is unknown. `evaluable` combines past eligibility, target availability and split membership for retrospective evaluation.
- The versioned label table and Parquet carry outcome fields. The prediction origin table contains no target fields or retrospective split metadata. Future schedules, production, target coverage and later event starts cannot influence forecast eligibility.

## Partitions

| Split | Origin interval (UTC) | Role |
| --- | --- | --- |
| Train | Before 2021-05-01 | Expanding chronological folds in Gate B |
| Validation | [2021-05-01, 2021-07-01) | Calibration |
| Validation | [2021-07-01, 2021-09-01) | Policy/threshold selection |
| Test | [2021-09-01, 2022-01-03) | Locked evaluation after policy freeze |

The full target hour must lie inside the partition. A target with an exclusive endpoint equal to the cutoff ends before any new-partition observations. The one-hour grid aligns with all cutoffs. The tests verify the last included origin and first origin in each period. Prior observations can cross a split boundary in the lookback because their timestamps precede the origin.

## As-of validation

Fixture tests append new events at and after `T`, extend a spanning interval after `T`, vary target availability and check exact same-machine lags. In advance of a prototype Copilot, the integration suite also compares predictive rows and past alarm and transition evidence from the full archive against a physical `s_1` prefix cut at 2021-11-01 00:00 UTC. The completed-interval sensitivity treats the entire record as available only at close and repeats the previous-hour eligibility checks within the primary cohort. These tests verify historical arithmetic and isolation. Record publication timing in an operating plant remains unverified.
