"""Apply the immutable fit artifacts to the final historical period."""

import duckdb
import numpy as np
import pandas as pd
from sklearn.metrics import precision_recall_curve, roc_curve

from analytics.contract import HOUR_SECONDS, LABEL_THRESHOLD_SECONDS, LABEL_VERSION
from analytics.gate_a import write_json

from .data import KEYS, cohort_counts, labels
from .explain import explanation_tables, local_examples, logistic_coefficients, permutation_importance
from .metrics import RATE_FIELDS, calibration_bins, decisions, metrics, ratio, uncertainty, utility_gate
from .models import anomaly_scores
from .report import render_reports


def export_parquet(folder, name, frame):
    with duckdb.connect() as db:
        db.from_df(frame).write_parquet(str(folder / f"{name}.parquet"), compression="zstd")


def export_csv(folder, name, rows):
    pd.DataFrame(rows).to_csv(folder / f"{name}.csv", index=False, float_format="%.12g")


def group_metrics(scored, y, scores, alerts):
    states = np.where(scored.state_before_origin.eq("downtime"), "ongoing downtime",
                      np.where(scored.state_before_origin.eq("unknown"), "unknown state", "known without downtime"))
    months = scored.prediction_origin.dt.strftime("%Y-%m")
    slices = {"machine": scored.equipment_ID, "month": months, "state": pd.Series(states)}
    rows = []
    for name, scores_by_model in scores.items():
        for scope, groups in slices.items():
            for value, origins in groups.groupby(groups, sort=True):
                index = origins.index.to_numpy()
                rows.append({"model": name, "scope": scope, "group": value,
                             **metrics(y[index], scores_by_model[index], alerts[name][index])})
    groups = pd.DataFrame(rows)
    machine_rows = groups.loc[groups.scope.eq("machine")]
    macro = machine_rows.groupby("model", sort=True)[list(RATE_FIELDS)].mean().reset_index()
    for field in RATE_FIELDS:
        macro[f"{field}_defined_machines"] = macro.model.map(machine_rows.groupby("model")[field].count())
    return groups, macro


def cohort_by_machine(test):
    return [{"scope": "fleet", **cohort_counts(test)}, *(
        {"scope": machine, **cohort_counts(frame)} for machine, frame in test.groupby("equipment_ID", sort=True)
    )]


def transfer_evaluation(scored, transfer):
    rows = []
    for machine, frame in scored.groupby("equipment_ID", sort=True):
        model = transfer[machine]
        _, probability = model.scores(frame)
        rows.append({"machine": machine, "family": model.family, "candidate": model.spec.key,
                     "validation_threshold": model.threshold,
                     **metrics(labels(frame), probability, decisions(probability, model.threshold))})
    return rows


def anomaly_evaluation(eligible, pipeline, config):
    scores = anomaly_scores(pipeline, eligible)
    flags = decisions(scores, config["threshold"])
    records = eligible[KEYS + ["max_feature_evidence_at"]].assign(
        split="test", unusualness=scores, validation_cutoff=config["threshold"], flagged=flags,
    )
    months = eligible.prediction_origin.dt.strftime("%Y-%m")
    groups = [("fleet", "fleet", eligible)]
    groups.extend(("machine", key, frame) for key, frame in eligible.groupby("equipment_ID", sort=True))
    groups.extend(("month", key, frame) for key, frame in eligible.groupby(months, sort=True))
    comparisons = []
    for scope, category, frame in groups:
        idx = frame.index.to_numpy()
        group_flags = flags[idx]
        observed_target = frame.evaluable.to_numpy()
        positives = frame.label.eq(1).fillna(False).to_numpy(dtype=bool)
        labeled_flags = int(np.count_nonzero(group_flags & observed_target))
        overlap = int(np.count_nonzero(group_flags & observed_target & positives))
        n_positive = int(np.count_nonzero(observed_target & positives))
        comparisons.append({"scope": scope, "group": category, "eligible": len(frame), "flagged": int(group_flags.sum()),
                            "flag_rate": float(group_flags.mean()), "median_score": float(np.median(scores[idx])),
                            "known_targets": int(observed_target.sum()), "flagged_known_targets": labeled_flags,
                            "next_hour_positive": n_positive, "positive_and_flagged": overlap,
                            "positive_share_of_flagged_known": ratio(overlap, labeled_flags),
                            "flag_share_of_known_positives": ratio(overlap, n_positive)})
    example_fields = ["state_before_origin", "downtime_seconds_1h", "alarm_starts_1h", "mean_downtime_seconds_6h", "qualified_hours_24h"]
    examples = records.join(eligible[example_fields]).sort_values(["unusualness", *KEYS], ascending=[False, True, True])
    examples = examples.groupby("equipment_ID", sort=True).head(1).reset_index(drop=True)
    return records, comparisons, examples


def run_evaluation(data, test, state, lock, folder, frozen):
    selected = lock["selected"]
    eligible = test.loc[test.eligible_at_origin].reset_index(drop=True)
    evaluable = eligible.evaluable.to_numpy()
    scored = eligible.loc[evaluable].reset_index(drop=True)
    y = labels(scored)
    probabilities, alerts, summaries, curves, calibration = {}, {}, {}, [], []
    predictive = []
    uncalibrated_metrics = []
    for name, model in state["models"].items():
        raw, calibrated = model.scores(eligible)
        if not (np.isfinite(calibrated).all() and ((calibrated >= 0) & (calibrated <= 1)).all()):
            raise ValueError(f"{name} returned invalid calibrated probabilities")
        alert = decisions(calibrated, model.threshold)
        probabilities[name], alerts[name] = calibrated[evaluable], alert[evaluable]
        summaries[name] = metrics(y, probabilities[name], alerts[name])
        uncalibrated_metrics.append({"model": name, **metrics(y, raw[evaluable], alerts[name])})
        version = lock["models"][name]["model_version"]
        origin = eligible.prediction_origin.dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        prediction_ids = version + ":" + eligible.equipment_ID + ":" + origin
        predictive.append(eligible[KEYS + ["max_feature_evidence_at", "state_before_origin"]].assign(
            model=name, model_version=version, prediction_id=prediction_ids, split="test", horizon_seconds=HOUR_SECONDS,
            calibrated_probability=calibrated, uncalibrated_score=raw,
            backtest_threshold=np.full(len(eligible), np.nan if model.threshold is None else model.threshold), backtest_alert=alert,
        ))
        p, r, _ = precision_recall_curve(y, probabilities[name])
        fpr, tpr, _ = roc_curve(y, probabilities[name])
        curves.extend({"model": name, "curve": "pr", "x": float(x), "y": float(value)} for x, value in zip(r, p))
        curves.extend({"model": name, "curve": "roc", "x": float(x), "y": float(value)} for x, value in zip(fpr, tpr))
        for scale, values in (("uncalibrated", raw[evaluable]), ("calibrated", probabilities[name])):
            calibration.extend({"model": name, "scale": scale, **row} for row in calibration_bins(y, values))

    predictions = pd.concat(predictive, ignore_index=True)
    selected_rows = predictions.loc[predictions.model.eq(selected)].reset_index(drop=True)
    selected_model = state["models"][selected]
    explanations, detail = explanation_tables(selected_model, eligible, selected_rows.prediction_id.to_numpy(),
                                               selected_rows.calibrated_probability.to_numpy(), lock["models"][selected]["model_version"])
    examples, examples_detail, example_alarms = local_examples(data, eligible, explanations, detail,
                                                               selected_rows.backtest_alert.to_numpy())
    importance = permutation_importance(selected_model, scored, probabilities[selected])
    cohorts = cohort_by_machine(test)
    groups, macro = group_metrics(scored, y, probabilities, alerts)
    confidence = uncertainty(scored, probabilities, alerts, selected)
    transfer = transfer_evaluation(scored, state["transfer"])
    anomaly, anomaly_summary, anomaly_examples = anomaly_evaluation(eligible, state["anomaly"], lock["anomaly"])
    persistence_rule = scored.downtime_seconds_1h.to_numpy() >= LABEL_THRESHOLD_SECONDS
    rule_metrics = metrics(y, scored.downtime_seconds_1h.to_numpy() / HOUR_SECONDS, persistence_rule)
    utility = utility_gate(summaries, selected, selected_model.threshold)
    outcome = eligible[KEYS + ["target_end", "label_available", "label", "next_downtime_seconds", "target_quality"]].assign(
        split="test", horizon_seconds=HOUR_SECONDS, label_version=LABEL_VERSION,
    )
    for name, frame in (("predictions", predictions), ("retrospective_outcomes", outcome), ("anomaly_scores", anomaly),
                        ("explanation_index", explanations), ("local_contributions", detail)):
        export_parquet(folder, name, frame)
    tables = {
        "test_metrics": [{"model": name, **summary} for name, summary in summaries.items()],
        "uncalibrated_metrics": uncalibrated_metrics,
        "test_slices": groups, "machine_macro": macro, "test_coverage": cohorts, "intervals_95": confidence,
        "transfer_metrics": transfer, "pr_roc_curves": curves, "calibration_bins": calibration,
        "grouped_permutation": importance, "logistic_coefficients": logistic_coefficients(state["models"]["logistic"]),
        "retrospective_examples": examples, "example_contributions": examples_detail, "example_alarm_evidence": example_alarms,
        "anomaly_summary": anomaly_summary, "anomaly_examples": anomaly_examples,
    }
    for name, table in tables.items():
        export_csv(folder, name, table)
    result = {"selected": selected, "test": summaries, "test_coverage": cohorts, "persistence_fixed_rule": rule_metrics,
              "max_shap_additivity_error": float(explanations.additivity_error.max()),
              "explanation_method": explanations.method.iloc[0], "explained_origins": len(explanations), "utility": utility}
    write_json(folder / "results.json", result)
    render_reports(lock, result, tables, folder, frozen)
    return result
