"""Full-dataset acceptance checks against a built versioned bundle."""

import json
import os
from pathlib import Path
import unittest

import duckdb

from analytics.contract import ROOT, connect, run_sql
from analytics.gate_a import DEFAULT_OUTPUT
from analytics.ingest import file_hash, verify_sources


class GateABundleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.output = Path(os.environ.get("PIADE_GATE_A_OUTPUT", DEFAULT_OUTPUT))
        if not (cls.output / "manifest.json").is_file():
            raise unittest.SkipTest("Build the Gate A bundle or set PIADE_GATE_A_OUTPUT before running data acceptance checks")
        cls.manifest = json.loads((cls.output / "manifest.json").read_text(encoding="utf-8"))
        cls.report = json.loads((cls.output / "qa.json").read_text(encoding="utf-8"))

    def test_source_and_artifact_identity(self):
        sources = self.manifest["sources"]
        facts = verify_sources({key: ROOT / entry["path"] for key, entry in sources.items()})
        self.assertEqual({key: entry["sha256"] for key, entry in facts.items()},
                         {key: entry["sha256"] for key, entry in sources.items()})
        self.assertEqual((sources["raw"]["rows"], sources["raw"]["columns"]), (429394, 10))
        self.assertEqual((sources["published"]["rows"], sources["published"]["columns"]), (23376, 164))
        for name, details in self.manifest["files"].items():
            with self.subTest(file=name):
                path = self.output / name
                self.assertEqual(path.stat().st_size, details["bytes"])
                self.assertEqual(file_hash(path), details["sha256"])

    def test_raw_and_published_audit_reproduce_observed_facts(self):
        raw = self.report["raw"]
        self.assertEqual((raw["adjacent_gaps_gt_1s"], raw["adjacent_overlaps_gt_1s"], raw["overlaps_by_prior_max"]), (1719, 6, 30))
        self.assertEqual((raw["elapsed_errors_gt_1ms"], raw["pandas_float_elapsed_gt_1ms"], raw["elapsed_errors_gt_2ms"]), (866, 1714, 0))
        self.assertEqual((raw["pi_declines"], raw["po_declines"], raw["cross_hour_intervals"]), (85, 82, 34792))
        published = self.report["published"]
        self.assertEqual(published["fractions_matching_start_attribution"], 23376)
        self.assertEqual((published["positive_downtime_rows"], published["zero_production_rows"], published["consecutive_pairs"]),
                         (23376, 388, 17668))
        self.assertEqual(published["null_alarm_cells"], 1473246)
        self.assertEqual(published["raw_codes_missing_from_published"], ["A_000", "A_014", "A_025"])
        self.assertTrue(all(count == 0 for count in self.report["checks"].values()))

    def test_real_cohort_and_preliminary_reproduction(self):
        with duckdb.connect(str(self.output / "piade.duckdb"), read_only=True) as db:
            self.assertEqual(db.sql("SELECT quality, count(*) FROM hourly_observed GROUP BY 1 ORDER BY 1").fetchall(),
                             [("overlap", 3), ("partial", 3378), ("qualified", 42244), ("unobserved", 31154)])
            self.assertEqual(db.sql("""SELECT split, count(*), sum(label), count(DISTINCT equipment_ID) FROM labeled_origins
                WHERE evaluable GROUP BY 1 ORDER BY min(prediction_origin)""").fetchall(), [
                ("train", 14572, 2844, 5), ("validation", 6541, 1361, 5), ("test", 7199, 1320, 5),
            ])
            self.assertEqual(db.sql("SELECT count(*), countif(retained_eligibility) FROM availability_sensitivity").fetchone(), (29078, 615))
        comparison = self.report["preliminary_comparison"]
        self.assertEqual(comparison["wider_mask_hours"], 6)
        self.assertEqual([row["evaluable"] for row in comparison["conservative_counts"]], [14571, 6541, 7198])
        self.assertEqual([row["label"] for row in comparison["restored_origins"]], [0, 0])

    def test_predictive_parquet_schema_excludes_archival_fields_and_outcomes(self):
        with duckdb.connect() as db:
            relation = db.read_parquet(str(self.output / "prediction_origins.parquet"))
            self.assertTrue({"prediction_origin", "eligible_at_origin", "max_feature_evidence_at"} <= set(relation.columns))
            self.assertFalse({"target_end", "label", "label_available", "next_downtime_seconds", "evaluable", "split", "end", "elapsed",
                              "pi", "po", "speed", "retained_eligibility"} & set(relation.columns))
            self.assertEqual(len(relation), 76779)
            self.assertEqual(relation.filter("max_feature_evidence_at > prediction_origin").count("*").fetchone()[0], 0)

    def test_real_prefix_matches_full_archive_for_s1(self):
        # Reconstruct the same origin history from a separate, physically truncated
        # input. Records starting at T are absent. A spanning interval closes at T.
        path = str((self.output / "piade.duckdb").resolve()).replace("'", "''")
        with connect() as db:
            db.execute(f"ATTACH '{path}' AS archive (READ_ONLY)")
            db.execute("""
                CREATE TEMP MACRO cutoff() AS TIMESTAMP_NS '2021-11-01 00:00:00';
                CREATE TEMP MACRO cutoff_tick() AS epoch_us(cutoff()) * 10;
                CREATE TEMP TABLE raw_events AS
                SELECT interval_start, equipment_ID, alarm, type, start,
                    CASE WHEN end_tick > cutoff_tick() THEN (cutoff_tick() // second_ticks())::DECIMAL(18,7)
                        ELSE "end" END AS "end",
                    CASE WHEN end_tick > cutoff_tick() THEN (cutoff_tick() - start_tick + ms_ticks() // 2) // ms_ticks()
                        ELSE elapsed END AS elapsed,
                    pi, po, speed
                FROM archive.raw_intervals WHERE equipment_ID = 's_1' AND start_tick < cutoff_tick();
            """)
            ongoing, later = db.sql("""SELECT countif(start_tick < cutoff_tick() AND end_tick > cutoff_tick()),
                countif(start_tick >= cutoff_tick()) FROM archive.raw_intervals WHERE equipment_ID = 's_1'""").fetchone()
            self.assertGreater(ongoing, 0)
            self.assertGreater(later, 0)
            for sql in ("01_intervals.sql", "02_hours.sql", "03_origins.sql"):
                run_sql(db, sql)
            for table, boundary in (("prediction_origins", "prediction_origin <= cutoff()"),
                                    ("hourly_alarm_summary", "clock_hour_start < cutoff()"),
                                    ("hourly_transition_summary", "clock_hour_start < cutoff()")):
                with self.subTest(table=table):
                    differences = db.sql(f"""
                        WITH full_prefix AS (SELECT * FROM archive.{table} WHERE equipment_ID = 's_1' AND {boundary}),
                            truncated AS (SELECT * FROM {table})
                        SELECT count(*) FROM (
                            (SELECT * FROM full_prefix EXCEPT ALL SELECT * FROM truncated)
                            UNION ALL (SELECT * FROM truncated EXCEPT ALL SELECT * FROM full_prefix)
                        )
                    """).fetchone()[0]
                    self.assertEqual(differences, 0)


if __name__ == "__main__":
    unittest.main()
