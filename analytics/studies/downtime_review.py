"""Reproduce the gap audit, major-stop feasibility, and alert-policy comparison."""

import argparse
import json
from pathlib import Path

from analytics.contract import HOUR_SECONDS, MACHINES, TICKS_PER_SECOND, connect
from analytics.gate_a import DEFAULT_OUTPUT as GATE_A
from analytics.gate_b import DEFAULT_OUTPUT as GATE_B, verified_lock
from analytics.gate_c import checked_files
from analytics.ingest import file_hash
from analytics.ml.data import DataBundle, labels
from analytics.ml.metrics import decisions, metrics, select_policy
from analytics.qa import rows

HORIZONS = (24, 48, 72)
HOUR_TICKS = HOUR_SECONDS * TICKS_PER_SECOND
MIN_VALIDATION_ROWS = 100
MIN_VALIDATION_PER_CLASS = 20


def gap_output(db):
    """Compare recorded counter snapshots bracketing entirely unobserved hours."""
    db.execute("""
        CREATE TEMP VIEW gap_counter_audit AS
        WITH snapshots AS (
            SELECT equipment_ID, start_tick, prior_max_end_tick, po, gap_ticks,
                lag(po) OVER w AS previous_po, lag(start_tick) OVER w AS previous_start_tick
            FROM raw_intervals
            WINDOW w AS (PARTITION BY equipment_ID ORDER BY start_tick)
        ), recording_gaps AS (
            SELECT * FROM snapshots WHERE gap_ticks >= hour_ticks()
        )
        SELECT h.equipment_ID, h.clock_hour_start, h.hour_start_tick, g.start_tick AS next_start_tick,
            g.previous_start_tick, g.po AS next_po, g.previous_po, g.po - g.previous_po AS po_delta,
            p.equipment_ID IS NOT NULL AS has_published_hour
        FROM hourly_observed AS h
        LEFT JOIN recording_gaps AS g ON h.equipment_ID = g.equipment_ID
            AND h.hour_start_tick >= g.prior_max_end_tick AND h.hour_start_tick + hour_ticks() <= g.start_tick
        LEFT JOIN published_hours AS p ON h.equipment_ID = p.equipment_ID AND h.clock_hour_start = p.interval_start
        WHERE h.quality = 'unobserved';
    """)
    counts = rows(db, """
        WITH counters AS (
            SELECT equipment_ID, hour_floor(start_tick) AS hour_start_tick, count(po) AS observations
            FROM raw_intervals GROUP BY 1, 2
        )
        SELECT count(*) AS unobserved_hours, countif(has_published_hour) AS published_keys,
            countif(coalesce(observations, 0) > 0) AS hours_with_raw_po,
            countif(po_delta > 0) AS bracket_increase_hours,
            countif(po_delta = 0) AS bracket_unchanged_hours, countif(po_delta < 0) AS bracket_decrease_hours,
            countif(po_delta IS NULL) AS hours_without_a_counter_pair,
            count(DISTINCT (g.equipment_ID, g.next_start_tick))
                FILTER (WHERE next_start_tick IS NOT NULL) AS distinct_bracketing_gaps
        FROM gap_counter_audit AS g LEFT JOIN counters USING (equipment_ID, hour_start_tick)
    """)[0]
    example = rows(db, """
        SELECT equipment_ID AS machine, strftime(clock_hour_start, '%Y-%m-%dT%H:%M:%SZ') AS hour,
            strftime(utc_time(previous_start_tick), '%Y-%m-%dT%H:%M:%SZ') AS previous_snapshot,
            strftime(utc_time(next_start_tick), '%Y-%m-%dT%H:%M:%SZ') AS next_snapshot,
            previous_po, next_po
        FROM gap_counter_audit WHERE po_delta > 0
        ORDER BY clock_hour_start, equipment_ID LIMIT 1
    """)
    return {**counts, "increase_example": example[0] if example else None}


def major_stop_support(db):
    """Count label support for new, observed stops with over 3,600 accrued seconds."""
    db.execute("""
        CREATE TEMP TABLE review_major_stops AS
        WITH elapsed AS (
            SELECT equipment_ID, downtime_episode_tick AS onset_tick, downtime_entry, end_tick,
                sum(end_tick - start_tick) OVER (
                    PARTITION BY equipment_ID, downtime_episode_tick ORDER BY start_tick
                    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
                ) AS accrued_ticks
            FROM raw_intervals WHERE type = 'downtime'
        ), confirmations AS (
            SELECT equipment_ID, onset_tick, bool_or(downtime_entry) AS observed_onset,
                min(end_tick - (accrued_ticks - hour_ticks() - 1))
                    FILTER (WHERE accrued_ticks > hour_ticks())::BIGINT AS confirmed_tick
            FROM elapsed GROUP BY 1, 2
        )
        SELECT * EXCLUDE (observed_onset) FROM confirmations AS c
        WHERE observed_onset AND confirmed_tick IS NOT NULL AND NOT EXISTS (
            SELECT 1 FROM hourly_observed AS h WHERE h.equipment_ID = c.equipment_ID AND h.has_overlap
                AND h.hour_start_tick >= hour_floor(c.onset_tick)
                AND h.hour_start_tick <= hour_floor(c.confirmed_tick - 1)
        );
    """)
    durations = []
    for horizon in HORIZONS:
        # Include one extra hour so a start just before the horizon can be confirmed.
        # RANGE follows actual clock time, and the count requires every bucket.
        by_role = rows(db, f"""
            WITH coverage AS (
                SELECT equipment_ID, hour_start_tick,
                    countif(coverage_qualified) OVER (
                        PARTITION BY equipment_ID ORDER BY hour_start_tick
                        RANGE BETWEEN CURRENT ROW AND {horizon * HOUR_TICKS} FOLLOWING
                    ) = {horizon + 1} AS evaluable
                FROM hourly_observed
            ), at_risk AS (
                SELECT p.equipment_ID, p.origin_tick, l.evaluation_role, c.evaluable
                FROM prediction_origins AS p JOIN labeled_origins AS l USING (equipment_ID, prediction_origin)
                JOIN coverage AS c ON p.equipment_ID = c.equipment_ID AND p.origin_tick = c.hour_start_tick
                WHERE p.eligible_at_origin AND p.state_before_origin NOT IN ('unknown', 'downtime')
                    AND utc_time(p.origin_tick + {horizon + 1} * hour_ticks()) <= CASE l.evaluation_role
                        WHEN 'train' THEN valid_from() WHEN 'calibration' THEN policy_from()
                        WHEN 'threshold' THEN test_from() ELSE test_until() END
            ), incidents AS (
                SELECT a.*, min(e.onset_tick) AS first_onset_tick
                FROM at_risk AS a LEFT JOIN review_major_stops AS e ON a.equipment_ID = e.equipment_ID
                    AND e.onset_tick >= a.origin_tick AND e.onset_tick < a.origin_tick + {horizon} * hour_ticks()
                    AND e.confirmed_tick <= a.origin_tick + {horizon + 1} * hour_ticks()
                GROUP BY ALL
            )
            SELECT evaluation_role AS period,
                count(*) AS eligible_after_boundary_purge,
                countif(evaluable) AS evaluable,
                countif(evaluable AND first_onset_tick IS NOT NULL) AS positives,
                count(DISTINCT (equipment_ID, first_onset_tick))
                    FILTER (WHERE evaluable AND first_onset_tick IS NOT NULL) AS distinct_first_onsets,
                count(DISTINCT (equipment_ID, first_onset_tick))
                    FILTER (WHERE first_onset_tick IS NOT NULL) AS observed_first_onsets_before_coverage_filter
            FROM incidents GROUP BY 1 ORDER BY 1
        """)
        durations.append({"hours": horizon, "periods": by_role})
    episodes = rows(db, """
        SELECT equipment_ID AS machine, count(*) AS observed_major_onsets
        FROM review_major_stops GROUP BY 1 ORDER BY 1
    """)
    return {"by_horizon": durations, "archive_episode_counts": episodes}


def threshold_policy(data, gate_b):
    """Set cutoffs on July–August, then compare against the already opened holdout."""
    lock, state, lock_hash = verified_lock(data, gate_b)
    selected = lock["selected"]
    model = state["models"][selected]
    validation = data.read_role("threshold").query("evaluable").copy()
    validation["probability"] = model.scores(validation)[1]
    policy = []
    for machine in MACHINES:
        group = validation.loc[validation.equipment_ID.eq(machine)]
        y = labels(group)
        p = group.probability.to_numpy()
        supported = len(y) >= MIN_VALIDATION_ROWS and min(y.sum(), len(y) - y.sum()) >= MIN_VALIDATION_PER_CLASS
        cutoff = select_policy(y, p)[0] if supported else model.threshold
        policy.append({"machine": machine, "candidate_cutoff": cutoff, "supported": bool(supported),
                       "validation": operating_points(y, p, model.threshold, decisions(p, cutoff))})

    # Candidate choices are complete before reading any previously scored test row.
    evaluation = gate_b / "evaluation"
    manifest = json.loads((evaluation / "manifest.json").read_text(encoding="utf-8"))
    if manifest["lock_sha256"] != lock_hash:
        raise ValueError("The scored holdout does not match the frozen policy inputs.")
    checked_files(evaluation, manifest, ("predictions.parquet", "retrospective_outcomes.parquet"))
    with connect() as db:
        test = db.execute("""
            SELECT p.equipment_ID, p.calibrated_probability AS probability, o.label
            FROM read_parquet(?) AS p
            JOIN read_parquet(?) AS o USING (equipment_ID, prediction_origin)
            WHERE p.model = ? AND o.label_available
            ORDER BY p.equipment_ID, p.prediction_origin
        """, [str(evaluation / "predictions.parquet"), str(evaluation / "retrospective_outcomes.parquet"), selected]).df()
    for result in policy:
        group = test.loc[test.equipment_ID.eq(result["machine"])]
        p = group.probability.to_numpy()
        result["test"] = operating_points(labels(group), p, model.threshold, decisions(p, result["candidate_cutoff"]))
    cutoffs = {row["machine"]: row["candidate_cutoff"] for row in policy}
    p = test.probability.to_numpy()
    candidate_alerts = test.probability.ge(test.equipment_ID.map(cutoffs).fillna(float("inf"))).to_numpy()
    return {"model_version": lock["models"][selected]["model_version"], "shared_cutoff": model.threshold,
            "minimum_validation_rows": MIN_VALIDATION_ROWS, "minimum_validation_each_class": MIN_VALIDATION_PER_CLASS,
            "machines": policy, "fleet_test": operating_points(labels(test), p, model.threshold, candidate_alerts)}


def operating_points(y, p, shared_cutoff, candidate_alerts):
    result = {}
    for name, alerts in (("shared", decisions(p, shared_cutoff)), ("candidate", candidate_alerts)):
        summary = metrics(y, p, alerts)
        result[name] = {key: summary[key] for key in (
            "n", "positives", "tp", "fp", "fn", "precision", "recall", "false_alerts_per_100"
        )}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gate-a", type=Path, default=GATE_A)
    parser.add_argument("--gate-b", type=Path, default=GATE_B)
    args = parser.parse_args()
    db_path = args.gate_a / "piade.duckdb"
    source = json.loads((args.gate_a / "manifest.json").read_text(encoding="utf-8"))
    if file_hash(db_path) != source["files"]["piade.duckdb"]["sha256"]:
        raise ValueError("The Gate A database differs from its reviewed artifact.")
    with connect() as db:
        # Attach the reviewed database read-only; all study tables are temporary.
        # DuckDB's ATTACH requires a string literal for the local path.
        database_path = str(db_path.resolve()).replace("'", "''")
        db.execute(f"ATTACH '{database_path}' AS reviewed (READ_ONLY)")
        db.execute("USE reviewed")
        gaps = gap_output(db)
        major = major_stop_support(db)
    policy = threshold_policy(DataBundle(args.gate_a), args.gate_b)
    print(json.dumps({"gap_output": gaps, "major_stop_support": major, "alert_policy": policy}, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
