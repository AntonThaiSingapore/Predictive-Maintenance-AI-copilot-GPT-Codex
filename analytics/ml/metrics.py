"""Ranking, probability, alert and time-block uncertainty metrics."""

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

from .protocol import BLOCK_DAYS, BOOTSTRAP_DRAWS, FALSE_ALERT_BUDGET, MIN_TEST_RECALL, SEED

RATE_FIELDS = ("average_precision", "roc_auc", "brier", "log_loss", "precision", "recall", "f1",
               "false_alerts_per_100", "alert_rate")


def ratio(a, b):
    return float(a / b) if b else None


def decisions(scores, threshold):
    if threshold is None:
        return np.zeros(len(scores), dtype=bool)
    return np.asarray(scores) >= threshold


def metrics(y, probabilities, alerts):
    count = len(y)
    positives = int(y.sum())
    negatives = count - positives
    tp = int(np.count_nonzero(alerts & (y == 1)))
    fp = int(np.count_nonzero(alerts & (y == 0)))
    fn = positives - tp
    tn = negatives - fp
    both_classes = positives > 0 and negatives > 0
    clipped = np.clip(probabilities, 1e-15, 1 - 1e-15)
    log_terms = y * np.log(clipped) + (1 - y) * np.log1p(-clipped)
    return {
        "n": count, "positives": positives, "prevalence": ratio(positives, count),
        "average_precision": float(average_precision_score(y, probabilities)) if both_classes else None,
        "roc_auc": float(roc_auc_score(y, probabilities)) if both_classes else None,
        "brier": float(np.mean((probabilities - y) ** 2)) if count else None,
        "log_loss": float(-np.mean(log_terms)) if count else None,
        "tp": tp, "fp": fp, "tn": tn, "fn": fn, "alerts": tp + fp,
        "precision": ratio(tp, tp + fp), "recall": ratio(tp, positives),
        "f1": ratio(2 * tp, 2 * tp + fp + fn), "false_alerts_per_100": ratio(100 * fp, count),
        "alert_rate": ratio(tp + fp, count),
    }


def threshold_tradeoff(y, scores):
    """Evaluate all distinct, inclusive score cutoffs, preserving entire ties."""
    if len(y) == 0:
        raise ValueError("Threshold selection requires labeled validation rows")
    order = np.argsort(-scores, kind="stable")
    sorted_scores = scores[order]
    tie_ends = np.r_[np.flatnonzero(np.diff(sorted_scores)), len(y) - 1]
    tp = np.cumsum(y[order])[tie_ends]
    alerts = tie_ends + 1
    fp = alerts - tp
    positives = int(y.sum())
    candidates = pd.DataFrame({
        "threshold": sorted_scores[tie_ends], "alerts": alerts, "tp": tp, "fp": fp,
        "recall": tp / positives if positives else np.nan, "precision": tp / alerts,
        "false_alerts_per_100": 100 * fp / len(y),
    })
    candidates["within_budget"] = candidates.false_alerts_per_100 <= FALSE_ALERT_BUDGET
    return candidates


def select_policy(y, scores):
    tradeoff = threshold_tradeoff(y, scores)
    feasible = tradeoff.loc[tradeoff.within_budget & tradeoff.tp.gt(0)]
    threshold = None
    if not feasible.empty:
        best = feasible.sort_values(["recall", "precision", "threshold"], ascending=False).iloc[0]
        threshold = float(best.threshold)
    tradeoff["selected"] = tradeoff.threshold.eq(threshold)
    # Include an explicit no-alert policy even when no score cutoff is useful.
    abstention = pd.DataFrame([{"threshold": np.nan, "alerts": 0, "tp": 0, "fp": 0, "recall": 0.0,
                                "precision": np.nan, "false_alerts_per_100": 0.0, "within_budget": True,
                                "selected": threshold is None}])
    return threshold, pd.concat([abstention, tradeoff], ignore_index=True)


def utility_gate(test_metrics, selected, threshold):
    final = test_metrics[selected]
    prevalence = test_metrics["prevalence"]
    persistence = test_metrics["persistence"]
    checks = {
        "ap_above_prevalence": final["average_precision"] > prevalence["average_precision"],
        "ap_above_persistence": final["average_precision"] > persistence["average_precision"],
        "brier_at_most_prevalence": final["brier"] <= prevalence["brier"],
        "validation_threshold_available": threshold is not None,
        "test_recall_at_least_20pct": final["recall"] >= MIN_TEST_RECALL,
        "test_false_alerts_at_most_10_per_100": final["false_alerts_per_100"] <= FALSE_ALERT_BUDGET,
    }
    return {"go": all(checks.values()), "checks": checks}


def calibration_bins(y, scores, bins=10):
    index = np.minimum((np.asarray(scores) * bins).astype(int), bins - 1)
    points = []
    for bin_id in range(bins):
        present = index == bin_id
        if present.any():
            points.append({"lower": bin_id / bins, "upper": (bin_id + 1) / bins, "n": int(present.sum()),
                           "mean_score": float(np.mean(scores[present])), "observed_rate": float(np.mean(y[present]))})
    return points


def uncertainty(frame, scores, alerts, selected):
    """Paired resampling of whole UTC weeks within each machine."""
    y = frame.label.to_numpy(dtype=np.int8)
    timestamps_ns = frame.prediction_origin.astype("datetime64[ns]").astype("int64")
    weeks = timestamps_ns // (BLOCK_DAYS * 86_400 * 10**9)
    groups = []
    for machine, machine_rows in frame.groupby("equipment_ID", sort=True):
        blocks = [rows.index.to_numpy() for _, rows in machine_rows.groupby(weeks.loc[machine_rows.index], sort=True)]
        groups.append((machine, blocks))

    rng = np.random.default_rng(SEED)
    values = []
    for _ in range(BOOTSTRAP_DRAWS):
        sampled = {machine: np.concatenate([blocks[i] for i in rng.integers(len(blocks), size=len(blocks))])
                   for machine, blocks in groups}
        fleet = np.concatenate(list(sampled.values()))
        for machine, idx in {"fleet": fleet, **sampled}.items():
            sample_y = y[idx]
            chosen = metrics(sample_y, scores[selected][idx], alerts[selected][idx])
            for key in ("average_precision", "brier", "recall", "false_alerts_per_100"):
                values.append((machine, selected, key, chosen[key]))
            if machine != "fleet":
                continue
            for name, score in scores.items():
                if name == selected:
                    continue
                result = metrics(sample_y, score[idx], alerts[name][idx])
                for key in ("average_precision", "brier", "recall", "false_alerts_per_100"):
                    values.append((machine, name, key, result[key]))
                if name in ("prevalence", "persistence") and chosen["average_precision"] is not None:
                    values.append((machine, selected, f"ap_minus_{name}", chosen["average_precision"] - result["average_precision"]))
                    values.append((machine, selected, f"brier_minus_{name}", chosen["brier"] - result["brier"]))
    estimates = pd.DataFrame(values, columns=["scope", "model", "metric", "value"])
    intervals = []
    for (scope, name, key), group in estimates.groupby(["scope", "model", "metric"], sort=True):
        finite = group.value.dropna()
        lower, upper = finite.quantile([0.025, 0.975]).tolist() if len(finite) else (None, None)
        n_blocks = sum(len(blocks) for machine, blocks in groups if scope in ("fleet", machine))
        intervals.append({"scope": scope, "model": name, "metric": key, "lower_95": lower, "upper_95": upper,
                          "valid_draws": len(finite), "machine_weeks": n_blocks})
    return intervals
