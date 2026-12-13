"""Training-reference local contributions and grouped held-out importance."""

import duckdb
import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.metrics import average_precision_score

from .data import ALARM_HOURS, labels
from .models import model_margin
from .protocol import FEATURE_UNITS, PERMUTATION_GROUPS, PERMUTATION_REPEATS, SEED

ADDITIVITY_TOLERANCE = 5e-5


def transformed_fields(model):
    transformer = model.pipeline.named_steps["features"]
    numeric = transformer.named_transformers_["numeric"]
    if model.family == "logistic":
        numeric_names = list(numeric.get_feature_names_out(model.spec.numeric))
    else:
        numeric_names = model.spec.numeric
    original = [name.removeprefix("missingindicator_") for name in numeric_names]
    encoded = transformer.named_transformers_["categorical"]
    for name, values in zip(model.spec.categorical, encoded.categories_):
        original.extend([name] * len(values))
    names = transformer.get_feature_names_out()
    if len(names) != len(original):
        raise ValueError("Explanation feature lineage differs from the frozen preprocessor")
    return list(names), np.asarray(original)


def contributions(model, frame):
    transformed = model.pipeline.named_steps["features"].transform(frame)
    estimator = model.pipeline.named_steps["estimator"]
    if model.family == "xgboost":
        native = estimator.get_booster().predict(xgb.DMatrix(transformed, nthread=2), pred_contribs=True).astype(float)
        effects, base = native[:, :-1], native[:, -1]
        reference = "Tree path expectation weighted by training cover"
        method = "TreeSHAP"
    else:
        reference_values = model.train_reference
        coefficients = estimator.coef_[0]
        effects = (transformed - reference_values) * coefficients
        base = np.full(len(frame), float(estimator.intercept_[0] + reference_values @ coefficients))
        reference = "Transformed feature means from labeled training origins"
        method = "Linear SHAP with training mean reference"
    margin = model_margin(model.pipeline, frame)
    errors = np.abs(effects.sum(axis=1) + base - margin)
    if float(errors.max()) > ADDITIVITY_TOLERANCE:
        raise ValueError(f"{method} failed the raw-margin additivity check. Max error {errors.max():g}")
    return effects, base, margin, method, reference


def explanation_tables(model, frame, prediction_ids, probability, model_version):
    effects, base, margin, method, reference = contributions(model, frame)
    _, lineage = transformed_fields(model)
    names = model.spec.numeric + model.spec.categorical
    grouped = np.column_stack([effects[:, lineage == name].sum(axis=1) for name in names])
    errors = np.abs(grouped.sum(axis=1) + base - margin)
    if float(errors.max()) > ADDITIVITY_TOLERANCE:
        raise ValueError("Grouped contributions failed the additivity check")
    ranks = np.argsort(np.argsort(-np.abs(grouped), axis=1, kind="stable"), axis=1) + 1
    header = frame[["equipment_ID", "prediction_origin", "max_feature_evidence_at"]].copy()
    header = header.assign(prediction_id=prediction_ids, model_version=model_version, method=method,
                           reference=reference, scale="raw log-odds margin", base_margin=base, model_margin=margin,
                           calibrated_probability=probability, additivity_error=errors)
    detail = []
    for column, feature in enumerate(names):
        category = feature in model.spec.categorical
        values = frame[feature].to_numpy()
        detail.append(pd.DataFrame({"prediction_id": prediction_ids, "feature": feature, "unit": FEATURE_UNITS[feature],
                                    "numeric_value": np.full(len(frame), np.nan) if category else values.astype(float),
                                    "category_value": values if category else None, "rank": ranks[:, column],
                                    "contribution_margin": grouped[:, column]}))
    table = pd.concat(detail, ignore_index=True).sort_values(["prediction_id", "rank"], ignore_index=True)
    table.insert(1, "evidence_id", table.prediction_id + ":feature:" + table.feature)
    return header, table


def logistic_coefficients(model):
    names, originals = transformed_fields(model)
    coeffs = model.pipeline.named_steps["estimator"].coef_[0]
    result = pd.DataFrame({"transformed_feature": names, "input_feature": originals, "coefficient_log_odds": coeffs,
                           "training_background_mean": model.train_reference})
    return result.sort_values("coefficient_log_odds", key=np.abs, ascending=False, ignore_index=True)


def permutation_importance(model, frame, base_scores):
    y = labels(frame)
    base = average_precision_score(y, base_scores)
    same_machine = [idx.to_numpy() for idx in frame.groupby("equipment_ID", sort=True).groups.values()]
    included = set(model.spec.numeric + model.spec.categorical)
    rng = np.random.default_rng(SEED)
    rows = []
    for group, members in PERMUTATION_GROUPS.items():
        fields = [name for name in members if name in included]
        if not fields:
            continue
        scope = "across machines" if fields == ["equipment_ID"] else "within machine"
        for repeat in range(1, PERMUTATION_REPEATS + 1):
            shuffled = frame.copy()
            order = np.arange(len(frame))
            if scope == "across machines":
                order = rng.permutation(order)
            else:
                for idx in same_machine:
                    order[idx] = rng.permutation(idx)
            for name in fields:
                shuffled[name] = frame[name].to_numpy()[order]
            _, probabilities = model.scores(shuffled)
            rows.append({"group": group, "features": ", ".join(fields), "permutation_scope": scope, "repeat": repeat,
                         "baseline_ap": float(base), "ap_drop": float(base - average_precision_score(y, probabilities))})
    return pd.DataFrame(rows)


def local_examples(data, frame, headers, detail, alerts):
    archive = frame[["equipment_ID", "prediction_origin", "label", "downtime_seconds_1h", "state_before_origin"]].copy()
    archive = archive.assign(prediction_id=headers.prediction_id, probability=headers.calibrated_probability, alert=alerts)
    cases = []
    for case, alert, label, largest in (("hit", True, 1, True), ("false alert", True, 0, True),
                                         ("missed burden", False, 1, False), ("low-risk negative", False, 0, False)):
        subset = archive.loc[archive.alert.eq(alert) & archive.label.eq(label).fillna(False)]
        if not subset.empty:
            chosen = subset.nlargest(1, "probability") if largest else subset.nsmallest(1, "probability")
            cases.append(chosen.assign(case=case))
    if not cases:
        cases.append(archive.nlargest(1, "probability").assign(case="high score"))
    examples = pd.concat(cases, ignore_index=True)
    features = detail.merge(examples[["prediction_id", "case"]], on="prediction_id", validate="many_to_one")
    positive = features.loc[features.contribution_margin.gt(0)].groupby("prediction_id", sort=False).head(3)
    negative = features.loc[features.contribution_margin.lt(0)].groupby("prediction_id", sort=False).head(3)
    examples_detail = pd.concat([positive, negative], ignore_index=True)
    with duckdb.connect() as db:
        db.register("example_origins", examples[["prediction_id", "equipment_ID", "prediction_origin"]])
        alarms = db.execute("""
            SELECT p.prediction_id, h.equipment_ID, h.clock_hour_start, p.prediction_origin AS window_end,
                h.alarm, h.activation_starts, h.left_censored_starts, h.active_seconds, h.downtime_seconds,
                p.prediction_id || ':previous-hour-alarm:' || h.alarm AS evidence_id
            FROM example_origins AS p JOIN read_parquet(?) AS h USING (equipment_ID)
            WHERE h.clock_hour_start = p.prediction_origin - INTERVAL '1 hour'
            QUALIFY row_number() OVER (PARTITION BY p.prediction_id ORDER BY h.active_seconds DESC, h.alarm) <= 3
            ORDER BY p.prediction_id, h.active_seconds DESC, h.alarm
        """, [str(data.folder / ALARM_HOURS)]).fetchdf()
    return examples, examples_detail, alarms
