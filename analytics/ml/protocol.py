"""Candidate grid and decisions set before opening the test period."""

from dataclasses import dataclass
from itertools import product

from analytics.contract import POLICY_START, TEST_END, TEST_START, VALIDATION_START

VERSION = "gate-b-v1"
SEED = 271828
FOLDS = (
    ("2020-11-01", "2021-01-01"),
    ("2021-01-01", "2021-03-01"),
    ("2021-03-01", VALIDATION_START),
)
PERIODS = {
    "train": (None, VALIDATION_START),
    "calibration": (VALIDATION_START, POLICY_START),
    "threshold": (POLICY_START, TEST_START),
    "test": (TEST_START, TEST_END),
}
FALSE_ALERT_BUDGET = 10.0  # Per 100 evaluable machine-hours.
MIN_TEST_RECALL = 0.20
ANOMALY_QUANTILE = 0.95
BOOTSTRAP_DRAWS = 400
BLOCK_DAYS = 7
PERMUTATION_REPEATS = 6
FAMILIES = ("prevalence", "persistence", "logistic", "xgboost")
MODEL_NAMES = {"prevalence": "Train prevalence", "persistence": "Prior downtime", "logistic": "Logistic", "xgboost": "XGBoost"}

# Units travel with grouped explanation evidence. Fields come from Gate A's
# feature-only table. The target, its availability and archive fields are absent.
RECENT = {
    "downtime_seconds_1h": "seconds",
    "production_seconds_1h": "seconds",
    "performance_loss_seconds_1h": "seconds",
    "scheduled_downtime_seconds_1h": "seconds",
    "alarm_starts_1h": "activations",
    "distinct_active_alarms_1h": "codes",
    "max_stop_seconds_1h": "seconds",
    "last_stop_entry_age_seconds": "seconds",
    "transitions_per_observed_hour_1h": "transitions per observed hour",
    "observation_age_seconds": "seconds",
}
HISTORY = {
    "downtime_seconds_2h": "seconds",
    "downtime_seconds_3h": "seconds",
    "mean_downtime_seconds_3h": "seconds",
    "mean_downtime_seconds_6h": "seconds",
    "mean_downtime_seconds_24h": "seconds",
    "stddev_downtime_seconds_6h": "seconds",
    "alarm_starts_6h": "activations",
    "qualified_hours_6h": "hours",
    "qualified_hours_24h": "hours",
    "observed_fraction_24h": "fraction",
}
FEATURE_UNITS = {**RECENT, **HISTORY, "state_before_origin": "state", "equipment_ID": "machine ID"}
PERMUTATION_GROUPS = {
    "Recent stops and alarms": ("downtime_seconds_1h", "alarm_starts_1h", "distinct_active_alarms_1h",
                                "max_stop_seconds_1h", "last_stop_entry_age_seconds", "state_before_origin"),
    "Recent operating mix": ("production_seconds_1h", "performance_loss_seconds_1h", "scheduled_downtime_seconds_1h"),
    "Transitions and observation age": ("transitions_per_observed_hour_1h", "observation_age_seconds"),
    "Trailing disruption": ("downtime_seconds_2h", "downtime_seconds_3h", "mean_downtime_seconds_3h",
                            "mean_downtime_seconds_6h", "mean_downtime_seconds_24h", "stddev_downtime_seconds_6h", "alarm_starts_6h"),
    "History coverage": ("qualified_hours_6h", "qualified_hours_24h", "observed_fraction_24h"),
    "Machine identity": ("equipment_ID",),
}


@dataclass(frozen=True)
class Candidate:
    family: str
    history: bool
    machine_id: bool
    setting: int

    @property
    def key(self):
        return "-".join((self.family, "history" if self.history else "recent",
                         "machine" if self.machine_id else "fleet", str(self.setting)))

    @property
    def numeric(self):
        return [*RECENT, *HISTORY] if self.history else list(RECENT)

    @property
    def categorical(self):
        return ["state_before_origin", "equipment_ID"] if self.machine_id else ["state_before_origin"]

    @property
    def parameters(self):
        if self.family == "logistic":
            return {"C": (0.1, 1.0)[self.setting], "solver": "lbfgs", "max_iter": 1000, "tol": 1e-7}
        return {"max_depth": (2, 3)[self.setting], "n_estimators": (220, 160)[self.setting],
                "learning_rate": 0.05, "min_child_weight": 12, "reg_lambda": 5.0,
                "tree_method": "hist", "device": "cpu", "n_jobs": 2, "objective": "binary:logistic"}

    def record(self):
        return {"candidate": self.key, "family": self.family, "history": self.history, "machine_id": self.machine_id,
                "setting": self.setting, "numeric": self.numeric, "categorical": self.categorical,
                "parameters": {**self.parameters, "random_state": SEED}}


def candidate_grid(transfer=False):
    machine_options = (False,) if transfer else (False, True)
    return [Candidate(*spec) for spec in product(FAMILIES[2:], (False, True), machine_options, (0, 1))]
