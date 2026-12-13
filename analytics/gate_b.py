"""Fit and freeze the Gate B protocol, then evaluate the locked test once per output directory."""

import argparse
from contextlib import contextmanager
from datetime import UTC, datetime
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import platform
from tempfile import TemporaryDirectory

import duckdb
import joblib
import pandas as pd
from threadpoolctl import threadpool_limits

from .contract import MACHINES, ROOT
from .gate_a import DEFAULT_OUTPUT as GATE_A_OUTPUT, write_json
from .ingest import file_hash
from .ml.data import DataBundle, cohort_counts
from .ml.models import fit_suite
from .ml import protocol

DEFAULT_OUTPUT = ROOT / "data/processed" / protocol.VERSION
MODEL_FILE = "fitted_models.joblib"
PRETEST_FILES = (
    "analytics/gate_b.py", "analytics/ml/protocol.py", "analytics/ml/data.py", "analytics/ml/models.py", "analytics/ml/metrics.py",
    "requirements-gate-a.txt", "requirements-gate-b.txt", "docs/13_GATE_B_PROTOCOL.md",
)


def now_utc():
    return datetime.now(UTC).isoformat()


def runtime():
    packages = ("duckdb", "pandas", "numpy", "scikit-learn", "scipy", "xgboost", "joblib", "matplotlib", "threadpoolctl")
    return {"python": platform.python_version(), "system": platform.system(), "architecture": platform.machine(),
            **{name: version(name) for name in packages}}


@contextmanager
def new_directory(destination):
    if destination.exists():
        raise FileExistsError(f"{destination} already exists. Use a new --output for an independent reproduction.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".gate-b-", dir=destination.parent) as directory:
        stage = Path(directory) / "build"
        stage.mkdir()
        yield stage
        if destination.exists():
            raise FileExistsError(f"Another run finalized {destination}")
        stage.rename(destination)


def digests(folder):
    return {path.name: {"sha256": file_hash(path), "bytes": path.stat().st_size}
            for path in sorted(folder.iterdir()) if path.is_file()}


def fit(data_folder, output):
    data = DataBundle(data_folder)
    with new_directory(output / "frozen") as stage:
        frames = {role: data.read_role(role) for role in ("train", "calibration", "threshold")}
        cohorts = {role: cohort_counts(frame) for role, frame in frames.items()}
        print("Verified Gate A lineage. Loaded training, calibration and policy roles only.", flush=True)
        with threadpool_limits(limits=1):
            model_state, evidence = fit_suite(frames, MACHINES)
        joblib.dump(model_state, stage / MODEL_FILE, compress=3)
        for name in ("fold_scores", "fold_counts", "candidate_selection", "validation_metrics", "threshold_tradeoff"):
            pd.DataFrame(evidence[name]).to_csv(stage / f"{name}.csv", index=False, float_format="%.17g")
        artifacts = digests(stage)
        model_hash = artifacts[MODEL_FILE]["sha256"]
        lock = {
            "version": protocol.VERSION, "frozen_at_utc": now_utc(), "data": data.lineage, "environment": runtime(),
            "implementation": {name: file_hash(ROOT / name) for name in PRETEST_FILES},
            "seed": protocol.SEED, "read_roles": list(frames), "cohorts": cohorts, "periods": protocol.PERIODS,
            "folds": protocol.FOLDS, "selection_rule": "largest mean expanding-fold AP, stable candidate order for ties",
            "selected": model_state["selected"],
            "models": {name: {**model.record(), "model_version": f"{protocol.VERSION}-{name}-{model_hash[:12]}"}
                       for name, model in model_state["models"].items()},
            "transfer": {machine: {**model.record(), "training_sizes_without_heldout_machine": evidence["transfer_sizes"][machine]}
                         for machine, model in model_state["transfer"].items()},
            "anomaly": evidence["anomaly"], "utility_policy": {"false_alerts_per_100_max": protocol.FALSE_ALERT_BUDGET,
                "test_recall_min": protocol.MIN_TEST_RECALL, "ap_must_exceed": ["prevalence", "persistence"],
                "brier_at_most": "prevalence"},
            "threshold_rule": "largest validation recall within the false-alert budget, then precision, then higher cutoff",
            "evaluation_protocol": {"bootstrap_draws": protocol.BOOTSTRAP_DRAWS, "block_days": protocol.BLOCK_DAYS,
                                    "permutation_repeats": protocol.PERMUTATION_REPEATS,
                                    "permutation_groups": protocol.PERMUTATION_GROUPS},
            "files": artifacts,
        }
        write_json(stage / "lock.json", lock)
    selected = lock["selected"]
    print(f"Froze {selected} and comparator artifacts. Selected validation threshold: {lock['models'][selected]['threshold']}")
    print(f"Model lock: {output / 'frozen' / 'lock.json'}")


def verified_lock(data, output):
    frozen = output / "frozen"
    lock_file = frozen / "lock.json"
    lock = json.loads(lock_file.read_text(encoding="utf-8"))
    if lock["version"] != protocol.VERSION or lock["data"] != data.lineage or lock["environment"] != runtime():
        raise ValueError("Frozen version, Gate A inputs or runtime differs from the evaluation environment")
    if lock["read_roles"] != ["train", "calibration", "threshold"]:
        raise ValueError("The model lock does not document a test-free fit")
    for name, checksum in lock["implementation"].items():
        if file_hash(ROOT / name) != checksum:
            raise ValueError(f"Frozen training protocol file changed: {name}")
    for name, item in lock["files"].items():
        if file_hash(frozen / name) != item["sha256"]:
            raise ValueError(f"Frozen artifact checksum mismatch: {name}")
    # This path contains the artifact produced by the local fit command, verified
    # against its lock before loading. Joblib files require trusted provenance.
    state = joblib.load(frozen / MODEL_FILE)
    if state["selected"] != lock["selected"] or any(
        model.threshold != lock["models"][name]["threshold"] for name, model in state["models"].items()
    ):
        raise ValueError("Fitted model choices and lock disagree")
    return lock, state, file_hash(lock_file)


def test_access(output, **event):
    with (output / "test_access.jsonl").open("a", encoding="utf-8") as stream:
        stream.write(json.dumps({"utc": now_utc(), **event}, allow_nan=False) + "\n")


def evaluate(data_folder, output):
    from .ml.evaluate import run_evaluation

    data = DataBundle(data_folder)
    lock, state, lock_hash = verified_lock(data, output)
    evaluation_code = {name: file_hash(ROOT / name) for name in (
        "analytics/ml/evaluate.py", "analytics/ml/explain.py", "analytics/ml/report.py",
    )}
    evaluation_hash = sha256(json.dumps(evaluation_code, sort_keys=True).encode()).hexdigest()
    with new_directory(output / "evaluation") as stage:
        test_access(output, event="opened", lock_sha256=lock_hash, evaluator_sha256=evaluation_hash, role="test")
        try:
            test = data.read_role("test")
            print("Opened final test after verifying the frozen model and threshold checksums.", flush=True)
            with threadpool_limits(limits=1):
                result = run_evaluation(data, test, state, lock, stage, output / "frozen")
            write_json(stage / "manifest.json", {"version": protocol.VERSION, "created_at_utc": now_utc(),
                "lock_sha256": lock_hash, "data": data.lineage, "runtime": runtime(), "evaluation_implementation": evaluation_code,
                "files": digests(stage), "selected": lock["selected"], "utility": result["utility"]})
        except Exception as error:
            test_access(output, event="failed", lock_sha256=lock_hash, error=type(error).__name__)
            raise
    test_access(output, event="completed", lock_sha256=lock_hash, eligible=int(test.eligible_at_origin.sum()),
                evaluable=int(test.evaluable.sum()), evaluation_manifest_sha256=file_hash(output / "evaluation" / "manifest.json"))
    print(f"Utility decision: {'GO' if result['utility']['go'] else 'NO-GO'}")
    print(f"Evaluation: {output / 'evaluation' / 'EXPERIMENT.md'}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("fit", "evaluate"))
    parser.add_argument("--data", type=Path, default=GATE_A_OUTPUT, help="Approved Gate A bundle")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Directory for frozen and evaluation artifacts")
    args = parser.parse_args()
    action = fit if args.phase == "fit" else evaluate
    try:
        action(args.data, args.output.resolve())
    except (OSError, ValueError, duckdb.Error) as error:
        parser.exit(1, f"Gate B {args.phase} failed. {error}\n")


if __name__ == "__main__":
    main()
