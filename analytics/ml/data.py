"""Read typed Gate A artifacts through fixed role-specific queries."""

import json
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from analytics.contract import LABEL_VERSION, MACHINES, VERSION as DATA_VERSION
from analytics.ingest import file_hash

from .protocol import HISTORY, PERIODS, RECENT

ORIGINS = "prediction_origins.parquet"
OUTCOMES = "labeled_origins.parquet"
ALARM_HOURS = "hourly_alarm_summary.parquet"
KEYS = ["equipment_ID", "prediction_origin"]


class DataBundle:
    def __init__(self, folder: Path):
        self.folder = folder.resolve(strict=True)
        manifest = json.loads((self.folder / "manifest.json").read_text(encoding="utf-8"))
        if manifest["pipeline_version"] != DATA_VERSION or manifest["contract"]["label_version"] != LABEL_VERSION:
            raise ValueError("The Gate A version or target differs from the approved contract")
        files = {}
        for name in (ORIGINS, OUTCOMES, ALARM_HOURS):
            actual = file_hash(self.folder / name)
            if actual != manifest["files"][name]["sha256"]:
                raise ValueError(f"Gate A checksum mismatch for {name}")
            files[name] = actual
        self.lineage = {"data_version": DATA_VERSION, "pipeline_sha256": manifest["pipeline_sha256"],
                        "label_version": LABEL_VERSION, "parquet_sha256": files,
                        "source_sha256": {key: source["sha256"] for key, source in manifest["sources"].items()}}

    def read_role(self, role: str) -> pd.DataFrame:
        start, end = PERIODS[role]
        features = ", ".join(f'p."{name}"' for name in (*RECENT, *HISTORY))
        with duckdb.connect(config={"threads": "2"}) as db:
            frame = db.execute(f"""
                SELECT p.equipment_ID, p.prediction_origin, p.max_feature_evidence_at, p.eligible_at_origin,
                    p.eligibility_status, p.state_before_origin, {features},
                    l.target_end, l.label_available, l.evaluable, l.label, l.next_downtime_seconds, l.target_quality
                FROM read_parquet(?) AS l
                JOIN read_parquet(?) AS p USING (equipment_ID, prediction_origin)
                WHERE l.evaluation_role = ?
                    AND (?::TIMESTAMP IS NULL OR l.prediction_origin >= ?::TIMESTAMP)
                    AND l.target_end <= ?::TIMESTAMP
                ORDER BY p.equipment_ID, p.prediction_origin
            """, [str(self.folder / OUTCOMES), str(self.folder / ORIGINS), role, start, start, end]).fetchdf()
        if frame.empty or frame.duplicated(KEYS).any() or set(frame.equipment_ID) - set(MACHINES):
            raise ValueError(f"Empty role, duplicate machine/origin key, or unexpected machine in {role}")
        if (frame.max_feature_evidence_at > frame.prediction_origin).any():
            raise ValueError(f"Future feature evidence found in {role}")
        if not (frame.target_end - frame.prediction_origin).eq(pd.Timedelta(hours=1)).all():
            raise ValueError(f"Unexpected target horizon found in {role}")
        if not (frame.eligible_at_origin & frame.label_available).eq(frame.evaluable).all():
            raise ValueError(f"Eligibility or label-availability inconsistency in {role}")
        if not frame.label.notna().eq(frame.label_available).all():
            raise ValueError(f"Label value and observability disagree in {role}")
        frame["state_before_origin"] = frame.state_before_origin.fillna("unknown")
        return frame


def labeled(frame):
    return frame.loc[frame.evaluable].reset_index(drop=True)


def labels(frame):
    return frame.label.to_numpy(dtype=np.int8)


def cohort_counts(frame):
    eligible = int(frame.eligible_at_origin.sum())
    evaluable = int(frame.evaluable.sum())
    count = len(frame)
    return {"origins": count, "past_eligible": eligible, "abstentions": count - eligible,
            "abstention_rate": (count - eligible) / count if count else None,
            "evaluable": evaluable, "positives": int(frame.loc[frame.evaluable, "label"].sum()),
            "unknown_target": eligible - evaluable, "unknown_target_rate": (eligible - evaluable) / eligible if eligible else None}
