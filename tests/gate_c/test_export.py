"""Gate C lineage, temporal scope and all-record replay artifact checks."""

from datetime import datetime, timedelta
import gzip
import json
import os
from pathlib import Path
import unittest

import duckdb

from analytics.gate_c import DEFAULT_OUTPUT, GATE_B
from analytics.ingest import file_hash


class ReplayExportTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(os.environ.get("PIADE_REPLAY_OUTPUT", DEFAULT_OUTPUT))
        if not (cls.root / "manifest.json").is_file():
            raise unittest.SkipTest("Build the Gate C replay export first")
        cls.manifest = json.loads((cls.root / "manifest.json").read_text())
        cls.gate_b = Path(os.environ.get("PIADE_GATE_B_OUTPUT", GATE_B))

    def test_all_assets_match_their_manifest_and_rebuild(self):
        for name, item in self.manifest["files"].items():
            path = self.root / name
            self.assertEqual(path.stat().st_size, item["bytes"], name)
            self.assertEqual(file_hash(path), item["sha256"], name)
        mirror = os.environ.get("PIADE_REPLAY_REPRODUCTION")
        if mirror:
            other = json.loads((Path(mirror) / "manifest.json").read_text())
            self.assertEqual(other["files"], self.manifest["files"])

    def test_every_prediction_matches_gate_b_and_keeps_evidence_before_origin(self):
        lock = json.loads((self.gate_b / "frozen/lock.json").read_text())
        self.assertEqual(self.manifest["modelVersion"], lock["models"][lock["selected"]]["model_version"])
        with duckdb.connect() as db:
            selected = db.execute("""SELECT prediction_id, calibrated_probability, backtest_alert FROM read_parquet(?)
                WHERE model = ? ORDER BY 1""", [str(self.gate_b / "evaluation/predictions.parquet"), lock["selected"]]).fetchall()
        expected = {prediction_id: (probability, alert) for prediction_id, probability, alert in selected}
        seen = {}
        for path in self.root.glob("snapshots/*/*.json.gz"):
            midnight = datetime.fromisoformat(path.name.removesuffix(".json.gz"))
            with gzip.open(path, "rt", encoding="utf-8") as stream:
                day = json.load(stream)
            for hour, record in day["origins"].items():
                origin = midnight + timedelta(hours=int(hour))
                self.assertFalse({"label", "target_end", "label_available", "next_downtime_seconds"} & record.keys())
                prediction = record["prediction"]
                self.assertEqual(record["eligible"], prediction is not None)
                if prediction is None:
                    continue
                self.assertLessEqual(datetime.fromisoformat(record["evidenceAt"]).replace(tzinfo=None), origin)
                self.assertNotIn(prediction["id"], seen)
                seen[prediction["id"]] = (prediction["probability"], prediction["alert"])
                explanation = prediction["explanation"]
                self.assertLessEqual(len(explanation["features"]), 6)
                self.assertAlmostEqual(explanation["baseMargin"] + explanation["otherMargin"] +
                    sum(feature["margin"] for feature in explanation["features"]), explanation["rawMargin"], places=10)
        self.assertEqual(len(seen), 7426)
        self.assertEqual(seen, expected)

    def test_retrospective_and_event_partitions_have_their_own_contract(self):
        outcomes = known = positive = 0
        for path in self.root.glob("outcomes/*/*.json.gz"):
            with gzip.open(path, "rt", encoding="utf-8") as stream:
                records = json.load(stream)
            for record in records.values():
                outcomes += 1
                known += record["available"]
                positive += record["label"] == 1
                self.assertEqual(record["available"], record["label"] is not None)
        self.assertEqual((outcomes, known, positive), (7426, 7199, 1320))
        for path in self.root.glob("events/*/*.json.gz"):
            with gzip.open(path, "rt", encoding="utf-8") as stream:
                for record in json.load(stream):
                    self.assertEqual(len(record), 6)
                    self.assertTrue(0 <= record[1] < record[2] < 2**53)
                    self.assertTrue(record[0].startswith(path.parent.name + ":"))

    def test_production_traces_only_include_outcomes_on_retrospective_route(self):
        app = self.root.parent / ".next/server/app"
        if not (app / "page.js.nft.json").is_file():
            self.skipTest("Build the Next.js production app to inspect its route traces")
        for trace in app.rglob("*.nft.json"):
            files = json.loads(trace.read_text())["files"]
            outcomes = any("replay-data/outcomes/" in name for name in files)
            self.assertEqual(outcomes, "retrospective" in trace.parts, str(trace))
