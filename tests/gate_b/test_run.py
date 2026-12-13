"""Acceptance checks on the final local model lock and evaluated artifacts."""

import json
import os
from pathlib import Path
import unittest

import duckdb
import pandas as pd

from analytics.gate_b import DEFAULT_OUTPUT, GATE_A_OUTPUT, verified_lock
from analytics.ingest import file_hash
from analytics.ml.data import DataBundle
from analytics.ml.explain import ADDITIVITY_TOLERANCE
from analytics.ml.metrics import utility_gate


class GateBArtifactsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(os.environ.get("PIADE_GATE_B_OUTPUT", DEFAULT_OUTPUT))
        cls.evaluation = cls.root / "evaluation"
        if not (cls.evaluation / "manifest.json").is_file():
            raise unittest.SkipTest("Run the Gate B fit and evaluation first")
        source = Path(os.environ.get("PIADE_GATE_A_OUTPUT", GATE_A_OUTPUT))
        cls.lock, _, cls.lock_hash = verified_lock(DataBundle(source), cls.root)
        cls.manifest = json.loads((cls.evaluation / "manifest.json").read_text())
        cls.results = json.loads((cls.evaluation / "results.json").read_text())

    def test_lock_precedes_test_and_all_artifact_hashes_match(self):
        self.assertEqual(self.lock["read_roles"], ["train", "calibration", "threshold"])
        self.assertEqual(self.manifest["lock_sha256"], self.lock_hash)
        events = [json.loads(line) for line in (self.root / "test_access.jsonl").read_text().splitlines()]
        self.assertEqual(events[0]["event"], "opened")
        self.assertEqual(events[-1]["event"], "completed")
        self.assertLessEqual(self.lock["frozen_at_utc"], events[0]["utc"])
        self.assertTrue(all(event["lock_sha256"] == self.lock_hash for event in events))
        revision = self.manifest.get("presentation_revision")
        if revision:
            archived = self.root / "manifest_before_plot_revision.json"
            self.assertEqual(file_hash(archived), events[-1]["evaluation_manifest_sha256"])
            self.assertEqual(file_hash(archived), revision["previous_manifest_sha256"])
            previous = json.loads(archived.read_text())
            changed = {name for name, entry in previous["files"].items() if self.manifest["files"][name] != entry}
            self.assertEqual(changed, set(revision["updated_files"]))
        else:
            self.assertEqual(file_hash(self.evaluation / "manifest.json"), events[-1]["evaluation_manifest_sha256"])
        for name, entry in self.manifest["files"].items():
            self.assertEqual(file_hash(self.evaluation / name), entry["sha256"], name)

    def test_comparators_and_fixed_policies_share_this_test_cohort(self):
        coverage = self.results["test_coverage"][0]
        self.assertEqual((coverage["past_eligible"], coverage["evaluable"], coverage["unknown_target"]), (7426, 7199, 227))
        self.assertEqual(set(self.results["test"]), {"prevalence", "persistence", "logistic", "xgboost"})
        for name, measured in self.results["test"].items():
            self.assertEqual((measured["n"], measured["positives"]), (7199, 1320), name)
            self.assertEqual(sum(measured[key] for key in ("tp", "fp", "fn", "tn")), 7199)
        selected = self.lock["selected"]
        self.assertEqual(self.results["utility"], utility_gate(self.results["test"], selected, self.lock["models"][selected]["threshold"]))
        fold_rows = pd.read_csv(self.root / "frozen" / "fold_counts.csv")
        for machine in self.lock["transfer"]:
            heldout = fold_rows.loc[fold_rows.scope.eq(machine)]
            self.assertEqual(len(heldout), 3)
            self.assertTrue(all(machine not in names.split(", ") for names in heldout.validation_machines))

    def test_validation_threshold_reapplies_the_frozen_policy_definition(self):
        trace = pd.read_csv(self.root / "frozen" / "threshold_tradeoff.csv", float_precision="round_trip")
        for name, model in self.lock["models"].items():
            candidates = trace.loc[trace.model.eq(name)]
            chosen = candidates.loc[candidates.selected]
            self.assertEqual(len(chosen), 1)
            feasible = candidates.loc[candidates.within_budget & candidates.tp.gt(0)]
            if model["threshold"] is None:
                self.assertTrue(feasible.empty)
                self.assertEqual(chosen.alerts.item(), 0)
            else:
                best = feasible.sort_values(["recall", "precision", "threshold"], ascending=False).iloc[0]
                self.assertEqual(model["threshold"], float(best.threshold))
                self.assertEqual(model["threshold"], float(chosen.threshold.item()))

    def test_predictions_and_anomalies_remain_independent_of_targets(self):
        with duckdb.connect() as db:
            predictive = db.read_parquet(str(self.evaluation / "predictions.parquet"))
            anomaly = db.read_parquet(str(self.evaluation / "anomaly_scores.parquet"))
            forbidden = {"label", "label_available", "target_end", "next_downtime_seconds", "target_quality", "evaluable"}
            self.assertFalse(forbidden & set(predictive.columns))
            self.assertFalse(forbidden & set(anomaly.columns))
            self.assertFalse({"unusualness", "flagged"} & set(predictive.columns))
            self.assertEqual((len(predictive), len(anomaly)), (7426 * 4, 7426))
            self.assertEqual(len(predictive.filter("max_feature_evidence_at > prediction_origin OR calibrated_probability NOT BETWEEN 0 AND 1")), 0)
            self.assertEqual(len(predictive.filter("backtest_alert <> coalesce(calibrated_probability >= backtest_threshold, false)")), 0)
            self.assertEqual(len(anomaly.filter("flagged <> (unusualness >= validation_cutoff)")), 0)
            outcomes = db.read_parquet(str(self.evaluation / "retrospective_outcomes.parquet"))
            self.assertEqual(len(outcomes.filter("NOT label_available AND label IS NULL")), 227)

    def test_local_contributions_recover_every_score_and_evidence_precedes_origin(self):
        with duckdb.connect() as db:
            result = db.execute("""
                WITH signed AS (SELECT prediction_id, sum(contribution_margin) AS contribution
                    FROM read_parquet(?) GROUP BY prediction_id)
                SELECT count(*), countif(max_feature_evidence_at > prediction_origin),
                    max(abs(base_margin + contribution - model_margin)), countif(contribution IS NULL)
                FROM read_parquet(?) LEFT JOIN signed USING (prediction_id)
            """, [str(self.evaluation / "local_contributions.parquet"), str(self.evaluation / "explanation_index.parquet")]).fetchone()
        self.assertEqual(result[:2], (7426, 0))
        self.assertLessEqual(result[2], ADDITIVITY_TOLERANCE)
        self.assertEqual(result[3], 0)
        evidence = pd.read_csv(self.evaluation / "example_alarm_evidence.csv", parse_dates=["clock_hour_start", "window_end"])
        self.assertTrue((evidence.window_end - evidence.clock_hour_start).eq(pd.Timedelta(hours=1)).all())

    def test_independent_rebuild_reproduces_frozen_and_evaluation_artifacts(self):
        mirror = os.environ.get("PIADE_GATE_B_REPRODUCTION")
        if not mirror:
            self.skipTest("Set PIADE_GATE_B_REPRODUCTION to compare an independent fit and evaluation")
        root = Path(mirror)
        self.assertNotEqual(root.resolve(), self.root.resolve())
        mirror_lock = json.loads((root / "frozen" / "lock.json").read_text())
        self.assertEqual({key: value for key, value in self.lock.items() if key != "frozen_at_utc"},
                         {key: value for key, value in mirror_lock.items() if key != "frozen_at_utc"})
        mirror_manifest = json.loads((root / "evaluation" / "manifest.json").read_text())
        self.assertEqual(self.manifest["files"], mirror_manifest["files"])
        for name, entry in mirror_manifest["files"].items():
            self.assertEqual(file_hash(root / "evaluation" / name), entry["sha256"], name)
