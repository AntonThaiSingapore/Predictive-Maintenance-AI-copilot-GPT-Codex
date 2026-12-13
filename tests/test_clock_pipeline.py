"""Small in-memory fixtures for the same SQL used on the historical data."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
import unittest

from analytics.contract import connect, run_sql
from analytics.ingest import RAW_COLUMNS
from analytics.qa import audit_raw, require_valid_raw

BASE = datetime(2020, 12, 31, 23, tzinfo=UTC)


def fixture(events, base=BASE):
    db = connect()
    columns = ", ".join(f'"{name}" {type_}' for name, type_ in RAW_COLUMNS.items())
    db.execute(f"CREATE TEMP TABLE raw_events ({columns})")
    epoch = Decimal(int(base.timestamp()))
    records = []
    for machine, start, end, state, alarm in events:
        start, end = Decimal(str(start)), Decimal(str(end))
        records.append((base + timedelta(seconds=float(start)), machine, alarm, state, epoch + start,
                        epoch + end, round((end - start) * 1000), 1, 1, 0))
    db.executemany("INSERT INTO raw_events VALUES (?,?,?,?,?,?,?,?,?,?)", records)
    return db


def build(events, base=BASE):
    db = fixture(events, base)
    for sql in ("01_intervals.sql", "02_hours.sql", "03_origins.sql"):
        run_sql(db, sql)
    return db


class ClockPipelineTest(unittest.TestCase):
    def test_half_open_boundary_and_inclusive_target_at_year_rollover(self):
        with build([
            ("s_1", 0, 3300, "production", "A_000"),
            ("s_1", 3300, 4200, "downtime", "A_001"),
            ("s_1", 4200, 7200, "production", "A_000"),
            ("s_1", 7200, 7500, "idle", "A_000"),
        ]) as db:
            self.assertEqual(db.sql("""SELECT clock_hour_start, coverage_seconds, downtime_seconds, production_seconds,
                idle_seconds, alarm_starts FROM hourly_observed ORDER BY clock_hour_start""").fetchall(), [
                (datetime(2020, 12, 31, 23), 3600, 300, 3300, 0, 1),
                (datetime(2021, 1, 1), 3600, 600, 3000, 0, 0),
                (datetime(2021, 1, 1, 1), 300, 0, 0, 300, 0),
            ])
            self.assertEqual(db.sql("""SELECT label, next_downtime_seconds, evaluable FROM labeled_origins
                WHERE prediction_origin = '2021-01-01'""").fetchone(), (1, 600, True))
            self.assertEqual(db.sql("""SELECT active_seconds, activation_starts FROM hourly_alarm_summary
                ORDER BY clock_hour_start""").fetchall(), [(300, 1), (600, 0)])

    def test_coverage_tolerance_does_not_impute_missing_time(self):
        with build([
            ("s_1", 0, 3599, "production", "A_000"),
            ("s_1", 3600, "7198.9999999", "idle", "A_000"),
        ]) as db:
            self.assertEqual(db.sql("""SELECT quality, coverage_ticks, state_transitions FROM hourly_observed
                ORDER BY clock_hour_start""").fetchall(), [
                ("qualified", 35990000000, 0), ("partial", 35989999999, 0),
            ])
            self.assertEqual(db.sql("""SELECT observation_age_seconds, state_before_origin FROM prediction_origins
                ORDER BY prediction_origin LIMIT 1""").fetchone(), (1, None))
            self.assertEqual(db.sql("""SELECT eligible_at_origin, label_available, label FROM labeled_origins
                ORDER BY prediction_origin LIMIT 1""").fetchone(), (True, False, None))

    def test_gaps_preserve_unknown_target_and_clock_lags_per_machine(self):
        with build([
            ("s_1", 0, 3600, "production", "A_000"),
            ("s_1", 7200, 7800, "downtime", "A_005"),
            ("s_1", 7800, 10800, "production", "A_000"),
            ("s_2", 0, 10800, "production", "A_000"),
        ]) as db:
            self.assertEqual(db.sql("""SELECT quality, coverage_seconds, downtime_seconds FROM hourly_observed
                WHERE equipment_ID = 's_1' AND clock_hour_start = '2021-01-01'""").fetchone(), ("unobserved", 0, None))
            self.assertEqual(db.sql("""SELECT eligible_at_origin, label_available, label, target_quality FROM labeled_origins
                WHERE equipment_ID = 's_1' AND prediction_origin = '2021-01-01'""").fetchone(), (True, False, None, "unobserved"))
            self.assertEqual(db.sql("""SELECT equipment_ID, downtime_seconds_2h, downtime_seconds_3h, qualified_hours_3h,
                mean_downtime_seconds_3h, observed_fraction_3h FROM prediction_origins
                WHERE prediction_origin = '2021-01-01 02:00:00' ORDER BY equipment_ID""").fetchall(), [
                ("s_1", None, 0, 2, 300, 2 / 3), ("s_2", 0, 0, 3, 0, 1),
            ])

    def test_nested_overlap_quarantines_touched_hours_and_never_double_counts(self):
        with build([
            ("s_1", 0, 7500, "production", "A_000"),
            ("s_1", 3500, 3700, "idle", "A_000"),
            ("s_1", 4300, 4500, "downtime", "A_002"),
            ("s_1", 7300, 10900, "downtime", "A_006"),
            ("s_1", 10900, 14400, "production", "A_000"),
        ]) as db:
            self.assertEqual(db.sql("""SELECT quality, coverage_seconds, downtime_seconds FROM hourly_observed
                ORDER BY clock_hour_start""").fetchall(), [("overlap", 3600, None)] * 3 + [("qualified", 3600, 100)])
            self.assertEqual(db.sql("SELECT countif(overlap_ticks > 0) FROM raw_intervals").fetchone()[0], 3)
            self.assertEqual(db.sql("""SELECT max_feature_evidence_at, observation_age_seconds FROM prediction_origins
                WHERE prediction_origin = '2021-01-01'""").fetchone(), (datetime(2021, 1, 1), None))
            self.assertEqual(db.sql("""SELECT alarm, activation_starts, active_seconds FROM hourly_alarm_summary""").fetchall(),
                             [("A_006", 0, 100)])

    def test_alarm_activation_gap_censoring_and_stop_continuity(self):
        with build([
            ("s_1", 0, 600, "production", "A_000"),
            ("s_1", 600, 900, "downtime", "A_001"),
            ("s_1", 900, 1100, "downtime", "A_001"),
            ("s_1", 1100, 1500, "downtime", "A_002"),
            ("s_1", 1800, 1900, "downtime", "A_002"),
            ("s_1", 1900, 3600, "production", "A_000"),
        ]) as db:
            self.assertEqual(db.sql("""SELECT alarm, activation_starts, left_censored_starts, intersecting_interval_rows,
                active_seconds FROM hourly_alarm_summary ORDER BY alarm""").fetchall(), [
                ("A_001", 1, 0, 2, 500), ("A_002", 1, 1, 2, 500),
            ])
            self.assertEqual(db.sql("""SELECT state_transitions, downtime_entries, max_stop_seconds
                FROM hourly_observed""").fetchone(), (2, 1, 900))

    def test_future_append_and_future_end_changes_leave_predictive_evidence_invariant(self):
        prefix = [("s_1", 0, 3000, "production", "A_000"), ("s_1", 3000, 4200, "downtime", "A_001")]

        def snapshot(db):
            forecasts = db.sql("SELECT * FROM prediction_origins WHERE prediction_origin <= '2021-01-01' ORDER BY 1, 3").fetchall()
            alarms = db.sql("SELECT * FROM hourly_alarm_summary WHERE clock_hour_start < '2021-01-01' ORDER BY 1, 2, 3").fetchall()
            transitions = db.sql("SELECT * FROM hourly_transition_summary WHERE clock_hour_start < '2021-01-01' ORDER BY 1, 2, 3, 4").fetchall()
            return forecasts, alarms, transitions

        with build(prefix) as db:
            expected = snapshot(db)
            self.assertEqual(db.sql("SELECT label FROM labeled_origins ORDER BY prediction_origin LIMIT 1").fetchone(), (None,))
            self.assertEqual(db.sql("SELECT retained_eligibility FROM availability_sensitivity").fetchone(), (False,))
        with build([*prefix, ("s_1", 4200, 7200, "production", "A_000")]) as db:
            self.assertEqual(snapshot(db), expected)
            self.assertEqual(db.sql("SELECT label FROM labeled_origins ORDER BY prediction_origin LIMIT 1").fetchone(), (1,))
        with build([*prefix, ("s_1", 3600, 3900, "idle", "A_002")]) as db:
            self.assertEqual(snapshot(db), expected)  # Future conflict starts exactly at T.
        with build([prefix[0], ("s_1", 3000, 7000, "downtime", "A_001")]) as db:
            self.assertEqual(snapshot(db), expected)
        with build([prefix[0], ("s_1", 3000, 3600, "downtime", "A_001")]) as db:
            self.assertEqual(snapshot(db), expected)
            self.assertEqual(db.sql("SELECT retained_eligibility FROM availability_sensitivity").fetchone(), (True,))

    def test_threshold_uses_exact_ticks_and_future_operation_is_irrelevant(self):
        with build([
            ("s_1", 0, 600, "performance_loss", "A_000"),
            ("s_1", 600, 3600, "idle", "A_000"),
            ("s_1", 3600, "4199.9999999", "downtime", "A_001"),
            ("s_1", "4199.9999999", 7200, "scheduled_downtime", "A_000"),
        ]) as db:
            self.assertEqual(db.sql("""SELECT eligible_at_origin, label, next_downtime_seconds, evaluable
                FROM labeled_origins ORDER BY prediction_origin LIMIT 1""").fetchone(), (True, 0, 599.9999999, True))

    def test_label_at_end_exclusive_partition_boundary(self):
        boundaries = [
            ("2021-05-01", "train", "calibration"), ("2021-07-01", "calibration", "threshold"),
            ("2021-09-01", "threshold", "test"), ("2022-01-03", "test", None),
        ]
        for date, previous_role, next_role in boundaries:
            with self.subTest(boundary=date):
                boundary = datetime.fromisoformat(date).replace(tzinfo=UTC)
                with build([("s_1", 0, 14400, "production", "A_000")], boundary - timedelta(hours=2)) as db:
                    self.assertEqual(db.sql("""SELECT evaluation_role, evaluable FROM labeled_origins
                        ORDER BY prediction_origin LIMIT 2""").fetchall(), [(previous_role, True), (next_role, next_role is not None)])

    def test_invalid_duration_halts_before_clipping(self):
        with fixture([("s_1", 0, 3600, "production", "A_000")]) as db:
            db.execute("UPDATE raw_events SET elapsed = elapsed - 3")
            run_sql(db, "01_intervals.sql")
            audit = audit_raw(db)
            self.assertEqual(audit["elapsed_errors_gt_2ms"], 1)
            with self.assertRaisesRegex(ValueError, "elapsed_errors_gt_2ms"):
                require_valid_raw(audit)


if __name__ == "__main__":
    unittest.main()
