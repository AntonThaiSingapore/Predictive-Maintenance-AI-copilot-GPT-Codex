"""Frozen Gate A data contract from docs/02, docs/03 and docs/04."""

from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
SQL_DIR = Path(__file__).with_name("sql")
VERSION = "gate-a-v1"
LABEL_VERSION = "next-hour-downtime-600s-v1"
STATES = ("idle", "production", "downtime", "performance_loss", "scheduled_downtime")
MACHINES = ("s_1", "s_2", "s_3", "s_4", "s_5")
TICKS_PER_SECOND = 10_000_000  # One tick = 100 ns, the CSV's maximum precision.
HOUR_SECONDS = 3600
MIN_COVERAGE_SECONDS = 3599
MIN_OPERATING_SECONDS = 600
LABEL_THRESHOLD_SECONDS = 600
ADJACENCY_MS = 1
ELAPSED_TOLERANCE_MS = 2
VALIDATION_START = "2021-05-01"
POLICY_START = "2021-07-01"
TEST_START = "2021-09-01"
TEST_END = "2022-01-03"


def connect(database: str = ":memory:") -> duckdb.DuckDBPyConnection:
    db = duckdb.connect(
        database,
        config={
            "threads": "4",
            "autoinstall_known_extensions": "false",
            "autoload_known_extensions": "false",
        },
    )
    db.execute("SET TimeZone = 'UTC'")
    db.execute(f"""
        CREATE TEMP MACRO second_ticks() AS {TICKS_PER_SECOND}::BIGINT;
        CREATE TEMP MACRO ms_ticks() AS second_ticks() // 1000;
        CREATE TEMP MACRO hour_ticks() AS {HOUR_SECONDS} * second_ticks();
        CREATE TEMP MACRO min_coverage_ticks() AS {MIN_COVERAGE_SECONDS} * second_ticks();
        CREATE TEMP MACRO min_operating_ticks() AS {MIN_OPERATING_SECONDS} * second_ticks();
        CREATE TEMP MACRO label_threshold_ticks() AS {LABEL_THRESHOLD_SECONDS} * second_ticks();
        CREATE TEMP MACRO adjacency_ticks() AS {ADJACENCY_MS} * ms_ticks();
        CREATE TEMP MACRO elapsed_tolerance_ticks() AS {ELAPSED_TOLERANCE_MS} * ms_ticks();
        CREATE TEMP MACRO hour_floor(t) AS (t // hour_ticks()) * hour_ticks();
        CREATE TEMP MACRO in_seconds(t) AS t::DOUBLE / second_ticks();
        CREATE TEMP MACRO utc_time(t) AS make_timestamp_ns(t * 100);
        CREATE TEMP MACRO valid_from() AS TIMESTAMP_NS '{VALIDATION_START}';
        CREATE TEMP MACRO policy_from() AS TIMESTAMP_NS '{POLICY_START}';
        CREATE TEMP MACRO test_from() AS TIMESTAMP_NS '{TEST_START}';
        CREATE TEMP MACRO test_until() AS TIMESTAMP_NS '{TEST_END}';
        CREATE TEMP MACRO label_version() AS '{LABEL_VERSION}';
    """)
    return db


def run_sql(db: duckdb.DuckDBPyConnection, name: str) -> None:
    db.execute((SQL_DIR / name).read_text(encoding="utf-8"))
