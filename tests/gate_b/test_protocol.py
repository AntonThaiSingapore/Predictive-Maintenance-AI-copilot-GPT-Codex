"""Unit checks for fit/evaluation boundaries using isolated fixture rows."""

import unittest

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from analytics.ml.explain import ADDITIVITY_TOLERANCE, contributions, transformed_fields
from analytics.ml.metrics import decisions, metrics, select_policy, utility_gate
from analytics.ml.models import RiskModel, build_pipeline, fold_slices
from analytics.ml.protocol import FOLDS, RECENT, Candidate


class GateBProtocolTest(unittest.TestCase):
    def test_policy_counts_false_alerts_per_evaluable_hour_and_preserves_ties(self):
        observed = np.array([1, 0, 1] + [0] * 17)
        scores = np.array([0.9, 0.9, 0.8] + [0.7] * 17)
        threshold, tradeoff = select_policy(observed, scores)
        self.assertEqual(threshold, 0.8)
        self.assertEqual(int(tradeoff.loc[tradeoff.threshold.eq(0.9), "alerts"].item()), 2)
        self.assertEqual(int(tradeoff.selected.sum()), 1)
        summary = metrics(observed, scores, decisions(scores, threshold))
        self.assertEqual((summary["tp"], summary["fp"], summary["false_alerts_per_100"], summary["recall"]), (2, 1, 5, 1))

    def test_constant_scores_can_leave_no_feasible_alert(self):
        y = np.array([0, 0, 1])
        p = np.array([0.5, 0.5, 0.5])
        threshold, trace = select_policy(y, p)
        self.assertIsNone(threshold)
        self.assertEqual(trace.loc[trace.selected, "alerts"].item(), 0)
        measured = metrics(y, p, decisions(p, threshold))
        self.assertIsNone(measured["precision"])
        self.assertEqual(measured["recall"], 0)

    def test_expanding_fold_labels_stay_inside_their_period(self):
        origins = pd.date_range("2020-10-31 22:00", "2021-05-01 01:00", freq="h")
        rows = pd.DataFrame({"prediction_origin": origins, "target_end": origins + pd.Timedelta(hours=1),
                             "label": np.arange(len(origins)) % 2})
        for (cutoff, end), (start, finish, train, valid) in zip(FOLDS, fold_slices(rows)):
            self.assertEqual((cutoff, end), (start, finish))
            self.assertEqual(train.target_end.max(), pd.Timestamp(cutoff))
            self.assertEqual(valid.prediction_origin.min(), pd.Timestamp(cutoff))
            self.assertEqual(valid.target_end.max(), pd.Timestamp(end))
            self.assertTrue(set(train.index).isdisjoint(valid.index))

    def test_train_only_preprocessing_and_both_explanation_paths(self):
        rng = np.random.default_rng(1)
        train = pd.DataFrame(rng.uniform(0, 300, size=(260, len(RECENT))), columns=list(RECENT))
        train["state_before_origin"] = "production"
        train["equipment_ID"] = "s_1"
        train.loc[0:5, "last_stop_entry_age_seconds"] = None
        y = train.downtime_seconds_1h.ge(150).to_numpy(dtype=int)
        external = train.iloc[:12].copy()
        external["equipment_ID"] = "s_5"
        external["last_stop_entry_age_seconds"] = 1e8
        for family in ("logistic", "xgboost"):
            with self.subTest(family=family), threadpool_limits(limits=1):
                spec = Candidate(family, False, True, 0)
                pipeline = build_pipeline(spec).fit(train, y)
                transformer = pipeline.named_steps["features"]
                self.assertEqual(transformer.named_transformers_["categorical"].categories_[1].tolist(), ["s_1"])
                model = RiskModel(family, pipeline, spec, train_reference=transformer.transform(train).mean(axis=0))
                effects, base, margin, _, _ = contributions(model, external)
                self.assertEqual(effects.shape[1], len(transformed_fields(model)[0]))
                self.assertTrue(np.any(np.abs(effects) > 1e-4))
                self.assertTrue(np.allclose(base + effects.sum(axis=1), margin, rtol=0, atol=ADDITIVITY_TOLERANCE))
                if family == "logistic":
                    imputer = transformer.named_transformers_["numeric"].named_steps["median"]
                    position = spec.numeric.index("last_stop_entry_age_seconds")
                    self.assertAlmostEqual(imputer.statistics_[position], train.last_stop_entry_age_seconds.median())

    def test_utility_fails_when_holdout_burden_exceeds_budget(self):
        def scores(ap, brier, recall=0.0, false_alerts=0.0):
            return dict(average_precision=ap, brier=brier, recall=recall, false_alerts_per_100=false_alerts)

        results = {"prevalence": scores(0.2, 0.16), "persistence": scores(0.3, 0.15),
                   "logistic": scores(0.4, 0.14, 0.45, 10.001)}
        decision = utility_gate(results, "logistic", 0.3)
        self.assertFalse(decision["go"])
        self.assertTrue(decision["checks"]["ap_above_persistence"])
        self.assertFalse(decision["checks"]["test_false_alerts_at_most_10_per_100"])
