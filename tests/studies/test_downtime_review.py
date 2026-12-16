"""Boundary fixtures for the longer-horizon feasibility labels."""

import unittest

from analytics.contract import connect
from analytics.studies.downtime_review import HOUR_TICKS, major_stop_support


class MajorStopStudyTest(unittest.TestCase):
    def test_strict_duration_known_onset_and_complete_horizon(self):
        origin = 1_609_459_200 * 10_000_000
        onset = origin + 5 * HOUR_TICKS
        with connect() as db:
            db.execute(f"""
                CREATE TABLE raw_intervals (
                    equipment_ID VARCHAR, type VARCHAR, downtime_episode_tick BIGINT,
                    downtime_entry BOOLEAN, start_tick BIGINT, end_tick BIGINT
                );
                CREATE TABLE hourly_observed AS
                    SELECT equipment_ID, hour * hour_ticks() + {origin} AS hour_start_tick,
                        NOT (equipment_ID = 's_3' AND hour = 6) AS coverage_qualified, false AS has_overlap
                    FROM unnest(['s_1', 's_2', 's_3', 's_4', 's_5']) AS machines(equipment_ID),
                        range(73) AS hours(hour);
                CREATE TABLE prediction_origins AS
                    SELECT DISTINCT equipment_ID, {origin}::BIGINT AS origin_tick,
                        utc_time({origin}) AS prediction_origin, true AS eligible_at_origin,
                        CASE WHEN equipment_ID = 's_5' THEN 'downtime' ELSE 'production' END AS state_before_origin
                    FROM hourly_observed;
                CREATE TABLE labeled_origins AS
                    SELECT equipment_ID, prediction_origin, 'train' AS evaluation_role FROM prediction_origins;
            """)
            half = onset + HOUR_TICKS // 2
            finish = onset + HOUR_TICKS
            db.executemany("INSERT INTO raw_intervals VALUES (?, 'downtime', ?, ?, ?, ?)", [
                ("s_1", onset, True, onset, finish),
                ("s_2", onset, True, onset, half),
                ("s_2", onset, False, half, finish + 1),
                ("s_3", onset, True, onset, finish + 1),
                ("s_4", onset, False, onset, finish + 1),
                ("s_5", onset, True, onset, finish + 1),
            ])
            support = major_stop_support(db)

        self.assertEqual(
            [row["machine"] for row in support["archive_episode_counts"]],
            ["s_2", "s_3", "s_5"],
        )
        for entry in support["by_horizon"]:
            train = entry["periods"][0]
            self.assertEqual(train["eligible_after_boundary_purge"], 4)
            self.assertEqual(train["evaluable"], 3)
            self.assertEqual(train["positives"], 1)
            self.assertEqual(train["distinct_first_onsets"], 1)


if __name__ == "__main__":
    unittest.main()
