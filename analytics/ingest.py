"""Verify the immutable inputs before typing them in DuckDB."""

import csv
from hashlib import sha256
from pathlib import Path

from .contract import MACHINES, ROOT, STATES

RAW_COLUMNS = {
    "interval_start": "TIMESTAMPTZ",
    "equipment_ID": "VARCHAR",
    "alarm": "VARCHAR",
    "type": "VARCHAR",
    "start": "DECIMAL(18,7)",
    "end": "DECIMAL(18,7)",
    "elapsed": "BIGINT",
    "pi": "BIGINT",
    "po": "BIGINT",
    "speed": "BIGINT",
}
PUBLISHED_FIXED_COLUMNS = {
    "interval_start": "TIMESTAMP",
    "equipment_ID": "VARCHAR",
    "count_sum": "BIGINT",
    "#changes": "DOUBLE",
    **{f"%{state}": "DOUBLE" for state in STATES},
    **{f"{before}/{after}": "DOUBLE" for before in STATES for after in STATES},
}
SOURCES = {
    "raw": (
        49_342_406, 429_394, "b52561a399d714aa3b084520d6bf86d66c1d2f010fc8cbe1d85b2332806fcb72",
    ),
    "published": (
        11_663_660, 23_376, "3488092fa9ec552967f8851df25c1d51fefa60be21091d4bfca342ed4c002691",
    ),
    "source_notes": (
        10_711, None, "e7dd58e434f3ed116111e5d2f054a1eb63945fb719ce5a9fcdbb7b3fffaca48b",
    ),
}


def file_hash(path: Path) -> str:
    with path.open("rb") as stream:
        return sha256_stream(stream)


def sha256_stream(stream) -> str:
    digest = sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(block)
    return digest.hexdigest()


def verify_sources(paths: dict[str, Path]) -> dict:
    facts = {}
    differences = []
    for name, path in paths.items():
        expected_size, _, expected_hash = SOURCES[name]
        size = path.stat().st_size
        actual_hash = file_hash(path)
        facts[name] = {
            "path": str(path.relative_to(ROOT) if path.is_relative_to(ROOT) else path),
            "bytes": size,
            "sha256": actual_hash,
        }
        if (size, actual_hash) != (expected_size, expected_hash):
            differences.append(
                f"{path}: {size} bytes and SHA-256 {actual_hash}; "
                f"audit expects {expected_size} bytes and {expected_hash}"
            )
    if differences:
        raise ValueError("Input identity differs from docs/02_DATASET_AUDIT.md.\n" + "\n".join(differences))
    return facts


def csv_header(path: Path) -> list[str]:
    with path.open(encoding="utf-8", newline="") as stream:
        return next(csv.reader(stream))


def published_schema(header: list[str]) -> tuple[dict[str, str], list[str]]:
    alarms = sorted(set(header) - PUBLISHED_FIXED_COLUMNS.keys())
    if (
        len(header) != 164
        or len(set(header)) != len(header)
        or not PUBLISHED_FIXED_COLUMNS.keys() <= set(header)
        or len(alarms) != 130
        or any(len(code) != 5 or not code.startswith("A_") or not code[2:].isdigit() for code in alarms)
    ):
        raise ValueError("Published CSV schema differs from the audited 164-field contract")
    return {name: PUBLISHED_FIXED_COLUMNS.get(name, "DOUBLE") for name in header}, alarms


def ingest(db, paths: dict[str, Path], sources: dict) -> list[str]:
    if csv_header(paths["raw"]) != list(RAW_COLUMNS):
        raise ValueError("Raw CSV header differs from the audited ordered 10-field contract")
    published_columns, alarms = published_schema(csv_header(paths["published"]))
    for name, table, columns in (
        ("raw", "raw_events", RAW_COLUMNS),
        ("published", "published_hours", published_columns),
    ):
        temporary = "TEMP " if name == "raw" else ""
        db.execute(
            f"CREATE {temporary}TABLE {table} AS SELECT * FROM "
            "read_csv(?, columns=?, auto_detect=false, header=true)",
            [str(paths[name]), columns],
        )
        rows = db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        if rows != SOURCES[name][1]:
            raise ValueError(f"{paths[name]} has {rows:,} data rows. Audit expects {SOURCES[name][1]:,}.")
        machines = db.execute(f'SELECT DISTINCT "equipment_ID" FROM {table} ORDER BY 1').fetchall()
        if tuple(row[0] for row in machines) != MACHINES:
            raise ValueError(f"Unexpected machine IDs in {paths[name]}: {machines}")
        sources[name].update(rows=rows, columns=len(columns), schema=columns)
    return alarms
