"""Fold-isolated model fitting, sigmoid calibration and separate anomaly scoring."""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBClassifier

from .data import labeled, labels
from .metrics import decisions, metrics, select_policy
from .protocol import ANOMALY_QUANTILE, FAMILIES, FOLDS, HISTORY, RECENT, SEED, Candidate, candidate_grid


def build_pipeline(spec: Candidate):
    numeric = "passthrough"
    if spec.family == "logistic":
        numeric = Pipeline([("median", SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True)),
                            ("scale", StandardScaler())])
    preprocessor = ColumnTransformer([
        ("numeric", numeric, spec.numeric),
        ("categorical", OneHotEncoder(handle_unknown="ignore", sparse_output=False), spec.categorical),
    ])
    model_class = LogisticRegression if spec.family == "logistic" else XGBClassifier
    estimator = model_class(**spec.parameters, random_state=SEED)
    return Pipeline([("features", preprocessor), ("estimator", estimator)])


def model_margin(pipeline, frame):
    features = pipeline.named_steps["features"].transform(frame)
    estimator = pipeline.named_steps["estimator"]
    if isinstance(estimator, XGBClassifier):
        return estimator.predict(features, output_margin=True).astype(float)
    return estimator.decision_function(features)


@dataclass
class RiskModel:
    family: str
    pipeline: Pipeline | None = None
    spec: Candidate | None = None
    prevalence: float | None = None
    calibrator: LogisticRegression | None = None
    threshold: float | None = None
    train_reference: np.ndarray | None = None

    def calibration_input(self, frame):
        if self.family == "prevalence":
            return np.full(len(frame), self.prevalence)
        if self.family == "persistence":
            return np.clip(frame.downtime_seconds_1h.to_numpy() / 3600.0, 0, 1)
        return model_margin(self.pipeline, frame)

    def scores(self, frame):
        raw = self.calibration_input(frame)
        uncalibrated = expit(raw) if self.pipeline is not None else raw
        calibrated = self.calibrator.predict_proba(raw.reshape(-1, 1))[:, 1] if self.calibrator is not None else uncalibrated
        return uncalibrated, calibrated

    def record(self):
        calibration = None
        if self.calibrator is not None:
            calibration = {"method": "sigmoid", "coefficient": float(self.calibrator.coef_[0, 0]),
                           "intercept": float(self.calibrator.intercept_[0]),
                           "input": "native margin" if self.pipeline is not None else "prior downtime divided by 3600"}
        return {"family": self.family, "candidate": self.spec.record() if self.spec else None,
                "train_prevalence": self.prevalence, "calibration": calibration, "threshold": self.threshold}


def fold_slices(train):
    for start, end in FOLDS:
        history = train.loc[(train.prediction_origin < pd.Timestamp(start)) & (train.target_end <= pd.Timestamp(start))]
        held_out = train.loc[(train.prediction_origin >= pd.Timestamp(start)) & (train.target_end <= pd.Timestamp(end))]
        if history.label.nunique() < 2 or held_out.label.nunique() < 2:
            raise ValueError(f"Insufficient class support for expanding fold {start} through {end}")
        yield start, end, history, held_out


def cross_validate(train, excluded_machine=None):
    scopes = excluded_machine or "fleet"
    specs = candidate_grid(transfer=excluded_machine is not None)
    scores = []
    counts = []
    for start, end, history, held_out in fold_slices(train):
        history_y = labels(history)
        held_out_y = labels(held_out)
        counts.append({"scope": scopes, "fold_start": start, "fold_end_exclusive": end, "training_rows": len(history),
                       "training_positives": int(history_y.sum()), "validation_rows": len(held_out),
                       "validation_positives": int(held_out_y.sum()), "validation_machines": ", ".join(sorted(held_out.equipment_ID.unique()))})
        predictions = {
            "prevalence": np.full(len(held_out), history_y.mean()),
            "persistence": held_out.downtime_seconds_1h.to_numpy() / 3600,
        }
        for spec in specs:
            fitted = build_pipeline(spec).fit(history, history_y)
            predictions[spec.key] = model_margin(fitted, held_out)
        for key, score in predictions.items():
            scores.append({"scope": scopes, "candidate": key, "fold_start": start, "fold_end_exclusive": end,
                           "average_precision": float(average_precision_score(held_out_y, score))})
    summary = pd.DataFrame(scores).groupby("candidate", sort=True).average_precision.agg(["mean", "std"])
    # Stable order resolves exact ties in favor of logistic, recent features,
    # pooled machine encoding and the first regularization/depth setting.
    ordered = sorted(specs, key=lambda spec: -summary.loc[spec.key, "mean"])
    selection = [{"scope": scopes, **spec.record(), "mean_fold_ap": float(summary.loc[spec.key, "mean"]),
                  "fold_ap_std": float(summary.loc[spec.key, "std"]), "rank": i}
                 for i, spec in enumerate(ordered, start=1)]
    winners = {family: next(spec for spec in ordered if spec.family == family) for family in FAMILIES[2:]}
    return ordered[0], winners, scores, counts, selection


def fit_risk(model, train, calibration, policy):
    if model.spec is not None:
        model.pipeline = build_pipeline(model.spec).fit(train, labels(train))
        if model.family == "logistic":
            model.train_reference = model.pipeline.named_steps["features"].transform(train).mean(axis=0)
    if model.family == "prevalence":
        model.prevalence = float(labels(train).mean())
    else:
        model.calibrator = LogisticRegression(C=1e6, solver="lbfgs", max_iter=1000, tol=1e-9)
        model.calibrator.fit(model.calibration_input(calibration).reshape(-1, 1), labels(calibration))
    _, validation_scores = model.scores(policy)
    model.threshold, tradeoff = select_policy(labels(policy), validation_scores)
    return model, tradeoff


def validation_metrics(model, calibration, policy):
    rows = []
    for role, frame in (("calibration_fit", calibration), ("policy_validation", policy)):
        raw, calibrated = model.scores(frame)
        frozen_alerts = decisions(calibrated, model.threshold)
        for scale, values in (("uncalibrated", raw), ("calibrated", calibrated)):
            rows.append({"role": role, "model": model.family, "scale": scale,
                         **metrics(labels(frame), values, frozen_alerts)})
    return rows


def fit_suite(frames, machines):
    train, calibration, policy = (labeled(frames[role]) for role in ("train", "calibration", "threshold"))
    selected, winners, fold_scores, fold_counts, selections = cross_validate(train)
    models = {}
    validation = []
    tradeoffs = []
    for family in FAMILIES:
        model, tradeoff = fit_risk(RiskModel(family, spec=winners.get(family)), train, calibration, policy)
        models[family] = model
        tradeoffs.append(tradeoff.assign(model=family))
        validation.extend(validation_metrics(model, calibration, policy))

    transfer = {}
    transfer_sizes = {}
    for machine in machines:
        other_train = train.loc[train.equipment_ID.ne(machine)]
        other_cal = calibration.loc[calibration.equipment_ID.ne(machine)]
        other_policy = policy.loc[policy.equipment_ID.ne(machine)]
        winner, _, scores, counts, selection = cross_validate(other_train, excluded_machine=machine)
        model, _ = fit_risk(RiskModel(winner.family, spec=winner), other_train, other_cal, other_policy)
        transfer[machine] = model
        fold_scores.extend(scores)
        fold_counts.extend(counts)
        selections.extend(selection)
        transfer_sizes[machine] = {"train": len(other_train), "calibration": len(other_cal), "threshold": len(other_policy)}

    anomaly, anomaly_metadata = fit_anomaly(frames["train"], frames["threshold"])
    state = {"selected": selected.family, "models": models, "transfer": transfer, "anomaly": anomaly}
    evidence = {"fold_scores": fold_scores, "fold_counts": fold_counts, "candidate_selection": selections,
                "validation_metrics": validation, "threshold_tradeoff": pd.concat(tradeoffs, ignore_index=True),
                "transfer_sizes": transfer_sizes, "anomaly": anomaly_metadata}
    return state, evidence


ANOMALY_FIELDS = [*RECENT, *HISTORY]


def anomaly_scores(pipeline, frame):
    transformed = pipeline.named_steps["median"].transform(frame[ANOMALY_FIELDS])
    return -pipeline.named_steps["forest"].score_samples(transformed)


def fit_anomaly(train, policy):
    train_eligible = train.loc[train.eligible_at_origin]
    policy_eligible = policy.loc[policy.eligible_at_origin]
    model = Pipeline([
        ("median", SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True)),
        ("forest", IsolationForest(n_estimators=200, max_samples=256, contamination="auto", n_jobs=2, random_state=SEED)),
    ]).fit(train_eligible[ANOMALY_FIELDS])
    scores = anomaly_scores(model, policy_eligible)
    threshold = float(np.quantile(scores, ANOMALY_QUANTILE, method="higher"))
    flagged = int(np.count_nonzero(decisions(scores, threshold)))
    return model, {"fields": ANOMALY_FIELDS, "reference_eligible": len(train_eligible), "validation_eligible": len(scores),
                   "validation_flagged": flagged, "validation_flag_rate": flagged / len(scores),
                   "threshold": threshold, "quantile": ANOMALY_QUANTILE, "quantile_method": "higher",
                   "validation_role": "threshold", "score": "negative Isolation Forest score_samples, higher is more unusual",
                   "parameters": {"n_estimators": 200, "max_samples": 256, "contamination": "auto", "random_state": SEED}}
