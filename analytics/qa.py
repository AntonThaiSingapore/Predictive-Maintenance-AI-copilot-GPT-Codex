"""Source integrity, reconciliation and cohort checks for Gate A."""

from .contract import STATES
from .ingest import PUBLISHED_FIXED_COLUMNS, RAW_COLUMNS

PRELIMINARY = {
    "machine": {"s_1": (10785, 2754), "s_2": (2703, 1207), "s_3": (3670, 558),
                "s_4": (4793, 475), "s_5": (6359, 531)},
    "split": {"train": (14571, 2844), "validation": (6541, 1361), "test": (7198, 1320)},
    "threshold": {5: 10441, 10: 5525, 15: 2951, 20: 1642, 30: 630},
}


def rows(db, query, params=None) -> list[dict]:
    cursor = db.execute(query, params or [])
    names = [description[0] for description in cursor.description]
    return [dict(zip(names, row)) for row in cursor.fetchall()]


def one(db, query) -> dict:
    return rows(db, query)[0]


def null_cells(columns) -> str:
    return " + ".join(f'count(*) FILTER (WHERE "{name}" IS NULL)' for name in columns)


def audit_raw(db) -> dict:
    originals = ", ".join(f'"{name}"' for name in RAW_COLUMNS)
    states = ", ".join(f"'{state}'" for state in STATES)
    return one(db, f"""
        WITH counter_history AS (
            SELECT *, lag(pi) OVER machine_time AS previous_pi, lag(po) OVER machine_time AS previous_po
            FROM raw_intervals
            WINDOW machine_time AS (PARTITION BY equipment_ID ORDER BY start_tick)
        )
        SELECT count(*) AS rows,
            {null_cells(RAW_COLUMNS)} AS null_cells,
            count(*) - count(DISTINCT ({originals})) AS duplicate_rows,
            count(*) - count(DISTINCT (equipment_ID, start_tick)) AS duplicate_machine_start,
            countif(end_tick <= start_tick OR start_tick < 0) AS invalid_endpoints,
            countif(type NOT IN ({states})) AS invalid_state,
            countif(NOT regexp_full_match(alarm, 'A_[0-9]{{3}}')) AS invalid_alarm,
            countif(pi < 0 OR po < 0 OR speed < 0 OR elapsed < 0) AS negative_fields,
            countif(text_start_error_ticks > ms_ticks()) AS text_start_errors_gt_1ms,
            max(text_start_error_ticks)::DOUBLE / ms_ticks() AS max_text_start_error_ms,
            countif(elapsed_error_ticks > elapsed_tolerance_ticks()) AS elapsed_errors_gt_2ms,
            countif(elapsed_error_ticks > ms_ticks()) AS elapsed_errors_gt_1ms,
            max(elapsed_error_ticks)::DOUBLE / ms_ticks() AS max_elapsed_error_ms,
            countif(start_tick % ms_ticks() <> 0) AS submillisecond_starts,
            countif(end_tick % ms_ticks() <> 0) AS submillisecond_ends,
            countif(start_tick - previous_end_tick > second_ticks()) AS adjacent_gaps_gt_1s,
            countif(gap_ticks > 0) AS union_gap_rows,
            countif(gap_ticks > second_ticks()) AS union_gaps_gt_1s,
            in_seconds(max(gap_ticks)) / 86400 AS max_gap_days,
            countif(previous_end_tick - start_tick > second_ticks()) AS adjacent_overlaps_gt_1s,
            countif(overlap_ticks > 0) AS overlaps_by_prior_max,
            countif(pi < previous_pi) AS pi_declines,
            countif(po < previous_po) AS po_declines,
            countif(end_tick > hour_floor(start_tick) + hour_ticks()) AS cross_hour_intervals,
            count(DISTINCT alarm) AS distinct_alarm_codes,
            count(DISTINCT (equipment_ID, hour_floor(start_tick))) AS start_hour_keys
        FROM counter_history
    """)


def require_valid_raw(audit: dict) -> None:
    required_zero = (
        "null_cells", "duplicate_rows", "duplicate_machine_start", "invalid_endpoints", "invalid_state",
        "invalid_alarm", "negative_fields", "text_start_errors_gt_1ms", "elapsed_errors_gt_2ms",
    )
    violations = {key: audit[key] for key in required_zero if audit[key] != 0}
    if violations:
        raise ValueError(f"Raw integrity checks failed before feature construction: {violations}")


def reconcile_published(db, alarms: list[str]) -> dict:
    alarm_identifiers = ", ".join(f'"{code}"' for code in alarms)
    alarm_sum = " + ".join(f'coalesce("{code}", 0)' for code in alarms)
    fraction_sum = " + ".join(f'"%{state}"' for state in STATES)
    fraction_invalid = " OR ".join(f'"%{state}" NOT BETWEEN 0 AND 1' for state in STATES)
    start_durations = ", ".join(
        f"coalesce(sum(elapsed) FILTER (WHERE type = '{state}'), 0) AS {state}_ms" for state in STATES
    )
    differences_from_start = ", ".join(
        f'abs(p."%{state}" - r.{state}_ms::DOUBLE / r.total_ms)' for state in STATES
    )
    differences_from_clock = ", ".join(
        f'abs(p."%{state}" - h.{state}_seconds / nullif(h.coverage_seconds, 0))' for state in STATES
    )
    db.execute(f"""
        CREATE TEMP TABLE published_missingness AS
        SELECT equipment_ID, alarm, count(*) AS cells, count(*) - count(value) AS null_cells
        FROM published_hours UNPIVOT INCLUDE NULLS (value FOR alarm IN ({alarm_identifiers}))
        GROUP BY equipment_ID, alarm;

        CREATE TABLE hourly_reconciliation AS
        WITH raw_start_bucket AS (
            SELECT equipment_ID, hour_floor(start_tick) AS hour_start_tick,
                sum(elapsed) AS total_ms, {start_durations}
            FROM raw_intervals GROUP BY equipment_ID, hour_start_tick
        )
        SELECT p.equipment_ID, p.interval_start AS clock_hour_start, h.quality AS clock_quality,
            h.coverage_seconds AS clock_coverage_seconds,
            r.total_ms / 1000.0 AS start_attributed_seconds,
            greatest({differences_from_start}) AS max_start_share_error,
            greatest({differences_from_clock}) AS max_clock_share_difference,
            p."%downtime" AS published_downtime_share,
            r.downtime_ms::DOUBLE / r.total_ms AS start_grouped_downtime_share,
            h.downtime_seconds / nullif(h.coverage_seconds, 0) AS clock_downtime_share_known
        FROM published_hours AS p
        LEFT JOIN raw_start_bucket AS r
            ON r.equipment_ID = p.equipment_ID AND utc_time(r.hour_start_tick) = p.interval_start
        LEFT JOIN hourly_observed AS h
            ON h.equipment_ID = p.equipment_ID AND h.clock_hour_start = p.interval_start;
    """)
    checks = one(db, f"""
        WITH published_order AS (
            SELECT *, lag(interval_start) OVER (PARTITION BY equipment_ID ORDER BY interval_start) AS previous_hour
            FROM published_hours
        )
        SELECT count(*) AS rows,
            count(*) - count(DISTINCT (equipment_ID, interval_start)) AS duplicate_keys,
            {null_cells(PUBLISHED_FIXED_COLUMNS)} AS non_alarm_null_cells,
            countif(interval_start <> date_trunc('hour', interval_start)) AS off_hour_keys,
            countif(abs({fraction_sum} - 1) > 1e-6 OR {fraction_invalid}) AS invalid_state_fractions,
            countif(abs(count_sum - ({alarm_sum})) > 1e-6) AS alarm_sum_mismatches,
            count(*) FILTER (WHERE previous_hour IS NOT NULL) AS adjacent_pairs,
            countif(interval_start - previous_hour = INTERVAL '1 hour') AS consecutive_pairs,
            countif("%downtime" > 0) AS positive_downtime_rows,
            countif("%production" = 0) AS zero_production_rows
        FROM published_order
    """)
    checks.update(one(db, """
        SELECT sum(cells)::BIGINT AS alarm_cells, sum(null_cells)::BIGINT AS null_alarm_cells,
            count(*) FILTER (WHERE null_cells = cells) AS all_null_machine_code_pairs,
            count(*) FILTER (WHERE null_cells > 0 AND null_cells < cells) AS mixed_null_machine_code_pairs
        FROM published_missingness
    """))
    checks.update(one(db, """
        SELECT count(*) FILTER (WHERE max_start_share_error IS NOT NULL) AS matched_start_keys,
            countif(max_start_share_error <= 1e-6) AS fractions_matching_start_attribution,
            max(max_start_share_error) AS max_start_share_error,
            countif(clock_quality = 'qualified') AS matched_qualified_clock_hours,
            countif(clock_quality = 'qualified' AND max_clock_share_difference > 1e-6) AS qualified_clock_fraction_differences,
            countif(start_attributed_seconds > 3600) AS start_attributed_beyond_hour,
            max(start_attributed_seconds) AS max_start_attributed_seconds
        FROM hourly_reconciliation
    """))
    raw_codes = {row[0] for row in db.sql("SELECT DISTINCT alarm FROM raw_intervals").fetchall()}
    checks["raw_codes_missing_from_published"] = sorted(raw_codes - set(alarms))
    checks["alarm_columns"] = len(alarms)
    return checks


def verify_derived(db, published: dict) -> dict:
    """Fail before exporting if a required consistency check fails."""
    checks = one(db, """
        SELECT
            (SELECT count(*) - count(DISTINCT (equipment_ID, clock_hour_start)) FROM hourly_observed) AS duplicate_hours,
            (SELECT count(*) - count(DISTINCT (equipment_ID, prediction_origin)) FROM prediction_origins) AS duplicate_origins,
            (SELECT count(*) - count(DISTINCT (equipment_ID, prediction_origin)) FROM labeled_origins) AS duplicate_labels,
            (SELECT count(*) FROM hourly_observed
                WHERE coverage_ticks NOT BETWEEN 0 AND hour_ticks()
                    OR (has_overlap AND downtime_seconds IS NOT NULL)
                    OR (quality = 'unobserved' AND (coverage_ticks <> 0 OR downtime_seconds IS NOT NULL))
                    OR (quality IN ('partial', 'qualified') AND abs(coverage_seconds - downtime_seconds
                        - production_seconds - performance_loss_seconds - idle_seconds - scheduled_downtime_seconds) > 1e-8)
            ) AS invalid_hour_coverage,
            (SELECT count(*) FROM prediction_origins WHERE max_feature_evidence_at > prediction_origin) AS future_feature_evidence,
            (SELECT count(*) FROM labeled_origins WHERE (label IS NOT NULL) <> label_available
                OR (next_downtime_seconds IS NOT NULL) <> label_available
                OR label <> (next_downtime_seconds >= in_seconds(label_threshold_ticks()))::UTINYINT
                OR target_end <> prediction_origin + INTERVAL '1 hour') AS invalid_labels,
            (SELECT count(*) FROM labeled_origins WHERE evaluable AND (
                (split = 'train' AND target_end > valid_from())
                OR (split = 'validation' AND (prediction_origin < valid_from() OR target_end > test_from()))
                OR (split = 'test' AND (prediction_origin < test_from() OR target_end > test_until()))
                OR (evaluation_role = 'calibration' AND target_end > policy_from())
                OR (evaluation_role = 'threshold' AND prediction_origin < policy_from())
                OR evaluation_role IS NULL)) AS split_boundary_violations,
            (SELECT 15 - count(DISTINCT (equipment_ID, split)) FROM labeled_origins WHERE evaluable) AS missing_machine_splits
    """)
    for key in ("duplicate_keys", "non_alarm_null_cells", "off_hour_keys", "invalid_state_fractions", "alarm_sum_mismatches"):
        checks[f"published_{key}"] = published[key]
    checks["published_unreconciled_rows"] = published["rows"] - published["fractions_matching_start_attribution"]
    if any(checks.values()):
        raise ValueError(f"Derived integrity checks failed: {checks}")
    return checks


def compare_preliminary(db) -> dict:
    # Reapply the audit's counts with a mask on the entire span of each later
    # overlap row. This wider, archival mask is used here for reconciliation only.
    db.execute("""
        CREATE TEMP TABLE conservative_hours AS
        SELECT DISTINCT s.equipment_ID, s.hour_start_tick
        FROM hour_segments AS s JOIN raw_intervals AS r USING (interval_id)
        WHERE r.overlap_ticks > 0;

        CREATE TEMP TABLE restored_origins AS
        SELECT l.*
        FROM labeled_origins AS l
        JOIN prediction_origins AS p USING (equipment_ID, prediction_origin)
        WHERE l.evaluable AND EXISTS (
            SELECT 1 FROM conservative_hours AS c
            WHERE c.equipment_ID = p.equipment_ID AND c.hour_start_tick IN (p.origin_tick - hour_ticks(), p.origin_tick)
        );
    """)
    return {
        "wider_mask_hours": db.sql("SELECT count(*) FROM conservative_hours").fetchone()[0],
        "restored_hours": rows(db, """
            SELECT h.equipment_ID, h.clock_hour_start, h.coverage_seconds, h.quality
            FROM hourly_observed AS h JOIN conservative_hours USING (equipment_ID, hour_start_tick)
            WHERE NOT h.has_overlap ORDER BY 1, 2
        """),
        "restored_origins": rows(db, """
            SELECT equipment_ID, prediction_origin, split, next_downtime_seconds, label
            FROM restored_origins ORDER BY 2, 1
        """),
        "conservative_counts": rows(db, """
            SELECT l.split, count(*) AS evaluable, sum(l.label)::BIGINT AS positives
            FROM labeled_origins AS l
            ANTI JOIN restored_origins AS r USING (equipment_ID, prediction_origin)
            WHERE l.evaluable GROUP BY l.split ORDER BY min(l.prediction_origin)
        """),
    }


def cohort(db) -> dict:
    return {
        "hours": rows(db, """SELECT equipment_ID, quality, count(*) AS machine_hours
            FROM hourly_observed GROUP BY 1, 2 ORDER BY 1, 2"""),
        "eligibility": rows(db, """SELECT eligibility_status, count(*) AS origins
            FROM prediction_origins GROUP BY 1 ORDER BY origins DESC, eligibility_status"""),
        "unknown_eligible": rows(db, """SELECT target_quality, count(*) AS origins
            FROM labeled_origins WHERE eligible_at_origin AND NOT label_available GROUP BY 1 ORDER BY 1"""),
        "machine_split": rows(db, """
            SELECT l.equipment_ID, l.split, l.evaluation_role, count(*) AS origins,
                countif(l.eligible_at_origin) AS past_eligible,
                countif(l.eligible_at_origin AND NOT l.label_available) AS eligible_unknown,
                countif(l.evaluable) AS evaluable,
                coalesce(sum(l.label) FILTER (WHERE l.evaluable), 0)::BIGINT AS positives,
                countif(a.retained_eligibility) AS completed_only_eligible,
                countif(a.retained_eligibility AND l.evaluable) AS completed_only_evaluable,
                countif(a.retained_eligibility AND l.evaluable AND l.label = 1) AS completed_only_positives,
                countif(l.evaluable AND p.state_before_origin = 'downtime') AS evaluable_already_down
            FROM labeled_origins AS l
            JOIN prediction_origins AS p USING (equipment_ID, prediction_origin)
            LEFT JOIN availability_sensitivity AS a USING (equipment_ID, prediction_origin)
            GROUP BY l.equipment_ID, l.split, l.evaluation_role ORDER BY 1, min(l.prediction_origin)
        """),
        "threshold_sensitivity": [
            {"minutes": minutes, **rows(db, """SELECT count(*) AS evaluable,
                countif(next_downtime_seconds >= ?) AS positives FROM labeled_origins WHERE evaluable""", [minutes * 60])[0]}
            for minutes in PRELIMINARY["threshold"]
        ],
        "overlap_hours": rows(db, """SELECT equipment_ID, clock_hour_start, coverage_seconds
            FROM hourly_observed WHERE has_overlap ORDER BY 2, 1"""),
    }
