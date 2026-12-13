"""Export the frozen PIADE holdout and bounded evidence for the local replay."""

import argparse
from collections import defaultdict
import csv
from datetime import UTC, datetime, timedelta
import gzip
import json
from pathlib import Path
import shutil

import duckdb

from .contract import MACHINES, ROOT, STATES, TICKS_PER_SECOND
from .gate_a import DEFAULT_OUTPUT as GATE_A, write_json
from .gate_b import DEFAULT_OUTPUT as GATE_B, new_directory
from .ingest import file_hash
from .qa import rows

DEFAULT_OUTPUT = ROOT / "web/replay-data"
SCHEMA = "piade-replay-1"
DAY_TICKS = 86400 * TICKS_PER_SECOND
FIGURES = ("ranking", "calibration", "threshold_policy", "confusion", "test_strata", "importance", "anomaly")


def utc_text(value):
    return value.replace(tzinfo=UTC).isoformat().replace("+00:00", "Z") if value is not None else None


def checked_files(folder, manifest, names):
    for name in names:
        if file_hash(folder / name) != manifest["files"][name]["sha256"]:
            raise ValueError(f"Input hash changed for {folder / name}")


def csv_rows(file):
    def value(cell):
        if cell == "":
            return None
        try:
            return int(cell)
        except ValueError:
            try:
                return float(cell)
            except ValueError:
                return cell

    with file.open(encoding="utf-8", newline="") as stream:
        return [{key: value(cell) for key, cell in row.items()} for row in csv.DictReader(stream)]


def compact_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = (json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    path.write_bytes(gzip.compress(payload, compresslevel=6, mtime=0) if path.suffix == ".gz" else payload)


def origin_rows(db, evaluation, lock):
    start, end = lock["periods"]["test"]
    return rows(db, """
        WITH chosen AS (SELECT * FROM read_parquet(?) WHERE model = ?)
        SELECT p.equipment_ID AS machine, p.prediction_origin AS origin, p.eligible_at_origin AS eligible,
            p.eligibility_status AS reason, p.max_feature_evidence_at AS evidence_at, p.observation_age_seconds AS age,
            p.state_before_origin AS state, c.prediction_id, c.calibrated_probability AS probability, c.backtest_alert AS alert,
            e.base_margin, e.model_margin, a.unusualness, a.flagged AS unusual
        FROM prediction_origins AS p
        LEFT JOIN chosen AS c USING (equipment_ID, prediction_origin)
        LEFT JOIN read_parquet(?) AS e ON c.prediction_id = e.prediction_id
        LEFT JOIN read_parquet(?) AS a ON p.equipment_ID = a.equipment_ID AND p.prediction_origin = a.prediction_origin
        WHERE p.prediction_origin >= ?::TIMESTAMP AND p.prediction_origin < ?::TIMESTAMP
        ORDER BY p.prediction_origin, p.equipment_ID
    """, [str(evaluation / "predictions.parquet"), lock["selected"], str(evaluation / "explanation_index.parquet"),
          str(evaluation / "anomaly_scores.parquet"), start, end])


def export_snapshots(db, stage, evaluation, origins, first, last):
    days = defaultdict(lambda: {"hours": {}, "origins": {}})
    contributions = defaultdict(list)
    for row in rows(db, """
        SELECT prediction_id, evidence_id AS id, feature, unit, numeric_value, category_value, contribution_margin AS margin
        FROM read_parquet(?) WHERE contribution_margin <> 0
        QUALIFY row_number() OVER (PARTITION BY prediction_id, sign(contribution_margin) ORDER BY rank) <= 3
        ORDER BY prediction_id, rank
    """, [str(evaluation / "local_contributions.parquet")]):
        contributions[row.pop("prediction_id")].append(row)

    # Persist the predictor's as-of snapshot separately from the target hour.
    # Every exported probability already existed in the frozen Gate B bundle.
    for row in origins:
        origin = row["origin"]
        prediction = None
        if row["eligible"] != (row["prediction_id"] is not None):
            raise ValueError("A test origin has inconsistent Gate A eligibility and Gate B prediction")
        if row["eligible"]:
            if row["evidence_at"] is None or row["evidence_at"] > origin:
                raise ValueError("Prediction evidence exceeds its origin")
            top = contributions[row["prediction_id"]]
            prediction = {"id": row["prediction_id"], "probability": row["probability"], "alert": row["alert"],
                          "anomaly": {"score": row["unusualness"], "flagged": row["unusual"]},
                          "explanation": {"baseMargin": row["base_margin"], "rawMargin": row["model_margin"],
                                          "otherMargin": row["model_margin"] - row["base_margin"] - sum(r["margin"] for r in top),
                                          "features": top}}
        days[row["machine"], origin.date().isoformat()]["origins"][origin.hour] = {
            "eligible": row["eligible"], "reason": row["reason"], "evidenceAt": utc_text(row["evidence_at"]),
            "ageSeconds": row["age"], "stateBefore": row["state"], "prediction": prediction,
        }

    prior = first - timedelta(hours=24)
    for row in rows(db, """
        SELECT equipment_ID AS machine, clock_hour_start AS hour, quality, coverage_seconds,
            idle_seconds, production_seconds, downtime_seconds, performance_loss_seconds, scheduled_downtime_seconds,
            state_transitions, downtime_entries, max_stop_seconds, last_usable_evidence_tick
        FROM hourly_observed WHERE clock_hour_start >= ? AND clock_hour_start < ? ORDER BY 1, 2
    """, [prior, last]):
        hour = row["hour"]
        days[row["machine"], hour.date().isoformat()]["hours"][hour.hour] = {
            "quality": row["quality"], "coverageSeconds": row["coverage_seconds"],
            "states": {name: row[f"{name}_seconds"] for name in STATES},
            "transitions": row["state_transitions"], "stopEntries": row["downtime_entries"],
            "maxStopSeconds": row["max_stop_seconds"], "alarms": [],
        }
    for row in rows(db, """
        SELECT equipment_ID AS machine, clock_hour_start AS hour, alarm AS code, activation_starts AS starts,
            left_censored_starts AS censored, active_seconds AS seconds, downtime_seconds
        FROM hourly_alarm_summary WHERE clock_hour_start >= ? AND clock_hour_start < ? ORDER BY 1, 2, 3
    """, [prior, last]):
        machine, hour = row.pop("machine"), row.pop("hour")
        days[machine, hour.date().isoformat()]["hours"][hour.hour]["alarms"].append(row)
    for (machine, date), day in sorted(days.items()):
        compact_json(stage / "snapshots" / machine / f"{date}.json.gz", day)


def export_events(db, stage, first, last):
    epoch = (first - timedelta(hours=24)).replace(hour=0, minute=0, second=0, microsecond=0)
    epoch_tick = int(epoch.replace(tzinfo=UTC).timestamp()) * TICKS_PER_SECOND
    end_tick = int(last.replace(tzinfo=UTC).timestamp()) * TICKS_PER_SECOND
    events = defaultdict(list)
    count = 0
    for machine, interval_id, start, end, state, alarm, activation in db.execute("""
        SELECT equipment_ID, interval_id, start_tick, end_tick, type, alarm, alarm_start
        FROM raw_intervals WHERE start_tick < ? AND end_tick > ? ORDER BY equipment_ID, start_tick
    """, [end_tick, epoch_tick]).fetchall():
        cursor, stop = max(start, epoch_tick), min(end, end_tick)
        count += 1
        # Offsets retain the raw 100 ns arithmetic within JavaScript's safe integer
        # range. Daily fragments bound lookups and are merged by stable interval ID.
        while cursor < stop:
            day = (cursor - epoch_tick) // DAY_TICKS
            boundary = min(stop, epoch_tick + (day + 1) * DAY_TICKS)
            events[machine, day].append([interval_id, cursor - epoch_tick, boundary - epoch_tick,
                                         state, alarm, bool(activation and cursor == start)])
            cursor = boundary
    for (machine, day), pieces in sorted(events.items()):
        date = (epoch + timedelta(days=day)).date().isoformat()
        compact_json(stage / "events" / machine / f"{date}.json.gz", pieces)
    return epoch, count


def export_outcomes(db, stage, evaluation):
    days = defaultdict(dict)
    for row in rows(db, """
        SELECT o.equipment_ID AS machine, o.prediction_origin AS origin, o.target_end,
            o.label_available AS available, o.label, o.next_downtime_seconds AS downtime_seconds,
            o.target_quality AS quality, coalesce(h.coverage_seconds, 0) AS coverage_seconds
        FROM read_parquet(?) AS o LEFT JOIN hourly_observed AS h
          ON h.equipment_ID = o.equipment_ID AND h.clock_hour_start = o.prediction_origin
        ORDER BY 1, 2
    """, [str(evaluation / "retrospective_outcomes.parquet")]):
        machine, origin = row.pop("machine"), row.pop("origin")
        row["target_end"] = utc_text(row["target_end"])
        days[machine, origin.date().isoformat()][origin.hour] = row
    for (machine, day), records in sorted(days.items()):
        compact_json(stage / "outcomes" / machine / f"{day}.json.gz", records)


def choose_default(origins):
    by_origin = defaultdict(list)
    for row in origins:
        if row["eligible"]:
            by_origin[row["origin"]].append(row)
    for at, records in by_origin.items():
        if len(records) == len(MACHINES) and any(row["alert"] for row in records):
            return at, max(records, key=lambda row: row["probability"])["machine"]
    at, records = max(by_origin.items(), key=lambda item: len(item[1]))
    return at, max(records, key=lambda row: row["probability"])["machine"]


def run(gate_a, gate_b, output):
    evaluated, frozen = gate_b / "evaluation", gate_b / "frozen"
    source = json.loads((gate_a / "manifest.json").read_text())
    lock = json.loads((frozen / "lock.json").read_text())
    evaluation = json.loads((evaluated / "manifest.json").read_text())
    if source["pipeline_sha256"] != lock["data"]["pipeline_sha256"] or evaluation["lock_sha256"] != file_hash(frozen / "lock.json"):
        raise ValueError("Gate A, frozen model and evaluation lineage must agree")
    checked_files(gate_a, source, ("piade.duckdb", *lock["data"]["parquet_sha256"]))
    checked_files(evaluated, evaluation, ("predictions.parquet", "explanation_index.parquet", "local_contributions.parquet",
        "retrospective_outcomes.parquet", "anomaly_scores.parquet", "results.json", "test_slices.csv", "intervals_95.csv",
        "transfer_metrics.csv", "anomaly_summary.csv", "calibration_bins.csv", *(f"{name}.png" for name in FIGURES)))
    checked_files(frozen, lock, ("validation_metrics.csv",))
    for name, expected in lock["data"]["parquet_sha256"].items():
        if source["files"][name]["sha256"] != expected:
            raise ValueError(f"Gate A dependency {name} differs from the frozen model")
    with new_directory(output) as stage, duckdb.connect(str(gate_a / "piade.duckdb"), read_only=True) as db:
        origins = origin_rows(db, evaluated, lock)
        first, last = origins[0]["origin"], origins[-1]["origin"]
        default, machine = choose_default(origins)
        export_snapshots(db, stage, evaluated, origins, first, last)
        epoch, timeline_count = export_events(db, stage, first, last)
        export_outcomes(db, stage, evaluated)
        results = json.loads((evaluated / "results.json").read_text())
        validation = {"test": results["test"], "coverage": results["test_coverage"], "utility": results["utility"],
                      "slices": csv_rows(evaluated / "test_slices.csv"), "intervals": csv_rows(evaluated / "intervals_95.csv"),
                      "transfer": csv_rows(evaluated / "transfer_metrics.csv"), "anomaly": csv_rows(evaluated / "anomaly_summary.csv"),
                      "calibration": csv_rows(evaluated / "calibration_bins.csv")}
        compact_json(stage / "validation.json", validation)
        (stage / "figures").mkdir()
        for name in FIGURES:
            shutil.copyfile(evaluated / f"{name}.png", stage / "figures" / f"{name}.png")
        policy = next(row for row in csv_rows(frozen / "validation_metrics.csv")
                      if row["role"] == "policy_validation" and row["scale"] == "calibrated" and row["model"] == lock["selected"])
        files = {path.relative_to(stage).as_posix(): {"sha256": file_hash(path), "bytes": path.stat().st_size}
                 for path in sorted(stage.rglob("*")) if path.is_file()}
        manifest = {"schema": SCHEMA, "generatedAt": utc_text(datetime.now(UTC)), "dataVersion": source["pipeline_version"],
                    "exporterSha256": file_hash(Path(__file__)),
                    "modelVersion": lock["models"][lock["selected"]]["model_version"], "modelFamily": lock["selected"],
                    "modelLockSha256": evaluation["lock_sha256"], "attribution": source["provenance"],
                    "split": "test", "periods": lock["periods"], "firstOrigin": utc_text(first), "lastOrigin": utc_text(last),
                    "defaultOrigin": utc_text(default), "defaultMachine": machine, "tickEpoch": utc_text(epoch),
                    "machines": MACHINES, "states": STATES, "targetSeconds": source["contract"]["minimum_next_downtime_seconds"],
                    "horizonSeconds": source["contract"]["horizon_seconds"], "threshold": lock["models"][lock["selected"]]["threshold"],
                    "anomalyCutoff": lock["anomaly"]["threshold"], "utilityGo": evaluation["utility"]["go"], "validationPolicy": policy,
                    "originCount": len(origins), "predictionCount": sum(row["eligible"] for row in origins), "eventCount": timeline_count,
                    "payloadBytes": sum(item["bytes"] for item in files.values()), "files": files}
        compact_json(stage / "manifest.json", manifest)
    print(f"Exported {manifest['predictionCount']:,} frozen forecasts and {timeline_count:,} historical intervals to {output}")
    print(f"Default replay is {manifest['defaultMachine']} at {manifest['defaultOrigin']}. Payload {manifest['payloadBytes']:,} bytes.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gate-a", type=Path, default=GATE_A)
    parser.add_argument("--gate-b", type=Path, default=GATE_B)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    try:
        run(args.gate_a, args.gate_b, args.output)
    except (OSError, ValueError, duckdb.Error) as error:
        parser.exit(1, f"Gate C export failed. {error}\n")


if __name__ == "__main__":
    main()
