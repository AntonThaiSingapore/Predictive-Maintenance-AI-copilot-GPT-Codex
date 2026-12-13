"""Reproduce the complete Gate A audit and time-safe data bundle."""

import argparse
import csv
import json
import platform
from datetime import UTC, datetime
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb
import pandas as pd

from . import contract, qa
from .eda import explore
from .ingest import file_hash, ingest, verify_sources
from .reporting import write_eda, write_qa

DEFAULT_RAW = contract.ROOT / "data/raw/raw_data.csv"
DEFAULT_PUBLISHED = contract.ROOT / "data/raw/sequences_1h_data.csv"
DEFAULT_OUTPUT = contract.ROOT / "data/processed" / contract.VERSION
SOURCE_NOTES = contract.ROOT / "source/PIADE_Dataset_Technical_Specification.md"
PARQUET_KEYS = {
    "hourly_observed": "equipment_ID, clock_hour_start",
    "hourly_alarm_summary": "equipment_ID, clock_hour_start, alarm",
    "hourly_transition_summary": "equipment_ID, clock_hour_start, from_state, to_state",
    "prediction_origins": "equipment_ID, prediction_origin",
    "labeled_origins": "equipment_ID, prediction_origin",
    "availability_sensitivity": "equipment_ID, prediction_origin",
    "hourly_reconciliation": "equipment_ID, clock_hour_start",
}


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, default=datetime.isoformat, allow_nan=False) + "\n", encoding="utf-8")


def manifest(stage, sources, tables):
    implementation_files = sorted([*Path(__file__).parent.glob("*.py"), *contract.SQL_DIR.glob("*.sql"),
                                   contract.ROOT / "requirements-gate-a.txt"])
    implementation = {path.relative_to(contract.ROOT).as_posix(): file_hash(path) for path in implementation_files}
    return {
        "pipeline_version": contract.VERSION,
        "pipeline_sha256": sha256(json.dumps(implementation, sort_keys=True).encode()).hexdigest(),
        "implementation": implementation,
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "runtime": {"python": platform.python_version(), "system": platform.system(), "architecture": platform.machine(),
                    **{package: version(package) for package in ("duckdb", "pandas", "matplotlib", "numpy")}},
        "sources": sources,
        "provenance": {
            "dataset": "Packaging Industry Anomaly DEtection (PIADE) Dataset, Tosato et al. (2022)",
            "version_doi": "https://doi.org/10.5281/zenodo.7071747",
            "mirror": "https://researchdata.cab.unipd.it/1459/",
            "data_license": "https://creativecommons.org/licenses/by/4.0/",
            "transformation": "State intervals clipped to UTC hours, coverage and alarm/transition QA, derived features and labels",
        },
        "contract": {
            "timezone": "UTC",
            "time_grid": "half-open clock hours",
            "ticks_per_second": contract.TICKS_PER_SECOND,
            "overlap_policy": "quarantine every hour intersecting an actual overlap portion",
            "adjacency_tolerance_ms": contract.ADJACENCY_MS,
            "elapsed_tolerance_ms": contract.ELAPSED_TOLERANCE_MS,
            "minimum_coverage_seconds": contract.MIN_COVERAGE_SECONDS,
            "minimum_previous_operating_seconds": contract.MIN_OPERATING_SECONDS,
            "label_version": contract.LABEL_VERSION,
            "horizon_seconds": contract.HOUR_SECONDS,
            "minimum_next_downtime_seconds": contract.LABEL_THRESHOLD_SECONDS,
            "validation_start_utc": contract.VALIDATION_START,
            "threshold_selection_start_utc": contract.POLICY_START,
            "test_start_utc": contract.TEST_START,
            "test_end_exclusive_utc": contract.TEST_END,
            "feature_availability": "idealized event-at-start replay with duration accrued up to the origin",
        },
        "tables": tables,
        "files": {
            path.name: {"bytes": path.stat().st_size, "sha256": file_hash(path)}
            for path in sorted(stage.iterdir()) if path.is_file()
        },
    }


def run(raw: Path, published: Path, output: Path) -> Path:
    paths = {"raw": raw.resolve(strict=True), "published": published.resolve(strict=True), "source_notes": SOURCE_NOTES}
    output = output.resolve()
    if output.exists():
        raise FileExistsError(f"Output already exists at {output}. Select a fresh --output path for a rebuild.")
    sources = verify_sources(paths)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".gate-a-", dir=output.parent) as temporary:
        stage = Path(temporary) / "build"
        stage.mkdir()
        db = contract.connect(str(stage / "piade.duckdb"))
        try:
            alarms = ingest(db, paths, sources)
            print("Verified source hashes, schemas and dimensions", flush=True)
            contract.run_sql(db, "01_intervals.sql")
            raw_audit = qa.audit_raw(db)
            qa.require_valid_raw(raw_audit)
            # Reproduce the preliminary float reader for the precision comparison only.
            numeric_text = pd.read_csv(paths["raw"], usecols=["start", "end", "elapsed"])
            error_ms = ((numeric_text["end"] - numeric_text["start"]) * 1000 - numeric_text["elapsed"]).abs()
            raw_audit["pandas_float_elapsed_gt_1ms"] = int(error_ms.gt(1).sum())
            raw_audit["pandas_float_elapsed_gt_2ms"] = int(error_ms.gt(2).sum())
            contract.run_sql(db, "02_hours.sql")
            contract.run_sql(db, "03_origins.sql")
            published_audit = qa.reconcile_published(db, alarms)
            validation = qa.verify_derived(db, published_audit)
            cohorts = qa.cohort(db)
            comparison = qa.compare_preliminary(db)
            print("Built clock hours, past-only origins, targets and fixed splits", flush=True)

            tables = {}
            for table, keys in PARQUET_KEYS.items():
                relation = db.sql(f"SELECT * FROM {table} ORDER BY {keys}")
                relation.write_parquet(str(stage / f"{table}.parquet"), compression="zstd")
                tables[table] = {"rows": len(relation), "schema": dict(zip(relation.columns, map(str, relation.types)))}
            detail = cohorts["machine_split"]
            with (stage / "split_counts.csv").open("w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=detail[0].keys())
                writer.writeheader()
                writer.writerows(detail)
            write_qa(stage, sources, raw_audit, published_audit, validation, cohorts, comparison)
            write_json(stage / "qa.json", {"raw": raw_audit, "published": published_audit, "checks": validation,
                                          "cohort": cohorts, "preliminary_comparison": comparison})
            largest_differences = qa.rows(db, """
                SELECT equipment_ID, clock_hour_start, start_attributed_seconds, clock_coverage_seconds,
                    published_downtime_share, clock_downtime_share_known
                FROM hourly_reconciliation WHERE clock_quality = 'qualified'
                ORDER BY abs(published_downtime_share - clock_downtime_share_known) DESC, equipment_ID, clock_hour_start
                LIMIT 5
            """)
            write_eda(stage, explore(db, stage), largest_differences)
            db.execute("CHECKPOINT")
        finally:
            db.close()
        verify_sources(paths)
        write_json(stage / "manifest.json", manifest(stage, sources, tables))
        if output.exists():
            raise FileExistsError(f"A build already finalized at {output}. Select a fresh --output path.")
        stage.rename(output)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=DEFAULT_RAW, help="Path to the audited raw event CSV")
    parser.add_argument("--published", type=Path, default=DEFAULT_PUBLISHED, help="Path to the audited hourly CSV")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="New directory for the versioned local bundle")
    args = parser.parse_args()
    try:
        output = run(args.raw, args.published, args.output)
    except (OSError, ValueError, duckdb.Error) as error:
        parser.exit(1, f"Gate A build failed. {error}\n")
    print(f"Built and verified Gate A bundle at {output}")


if __name__ == "__main__":
    main()
