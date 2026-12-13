# Gate A data-readiness review

**Status** · Verified locally and awaiting Anton Thai’s approval for the historical benchmark.

## Measured data readiness

The full build verified the audited CSVs and source notes. It reconstructed 76,779 UTC machine-hours from the raw intervals and calculated union coverage, clipped state durations, observed transitions and past eligibility. There are 31,154 unobserved hours, 3,378 partial hours and three hours with overlap conflicts. The remaining 42,244 hours pass coverage and overlap checks.

| Period | Past-eligible | Unknown outcome | Evaluable | Positive | Positive rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| Training through April 2021 | 14,948 | 376 | 14,572 | 2,844 | 19.52% |
| Calibration in May–June 2021 | 3,738 | 82 | 3,656 | 687 | 18.79% |
| Policy selection in July–August 2021 | 2,966 | 81 | 2,885 | 674 | 23.36% |
| Test from September 2021 through 2 January 2022 | 7,426 | 227 | 7,199 | 1,320 | 18.34% |
| Total | 29,078 | 766 | 28,312 | 5,525 | 19.51% |

All five machines appear in each partition. The July–August `s_5` sample has 39 evaluable origins and two positives, which limits machine-specific estimates in that window. For 2,751 evaluable origins, downtime was already observed immediately before the origin. Of those, 1,394 meet the next-hour burden threshold. Persistence and ongoing-stop strata are therefore important comparisons in Gate B. [Split counts](../data/processed/gate-a-v1/split_counts.csv)

The six-hour wider overlap mask reproduces the preliminary count of 28,310 evaluable origins. Quarantining only the three clock hours that contain actual overlap restores three qualified buckets and two evaluable negatives. One negative is in training and one is in test. All five descriptive burden-threshold positive counts match the audit. The production and coverage cutoffs and the chronological split follow the engineering and ML specifications. [Comparison and restored UTC keys](../data/processed/gate-a-v1/QA.md)

The published state fractions match grouping `elapsed` by the start hour at 23,376 of 23,376 keys. Among 22,656 published keys whose reconstructed clock hours qualify, 22,650 differ in at least one wall-clock state share. There are 12,374 published buckets to which the start-hour method attributes over 3,600 seconds. The reconstruction uses the actual interval intersections for every forecast feature and target. [Reconciliation examples](../data/processed/gate-a-v1/EDA.md)

## Acceptance checks

| Check | Status | Evidence |
| --- | --- | --- |
| Source identity and structure | Pass | Three SHA-256 matches, expected CSV shapes, verified state and field types |
| Raw quality and coverage | Pass | Zero endpoint, null, duplicate, invalid code and greater-than-2-ms duration violations. Gaps and conflicts are retained as flags. |
| Half-open intervals and exact targets | Pass | Tests cover the year boundary, exact 600 seconds, a submillisecond threshold case, unknown labels and no duration imputation. |
| Nested overlaps, activation censoring and machine isolation | Pass | Tests check union coverage, affected-hour quarantine, observed transitions and same-machine clock joins. |
| Future evidence invariance | Pass | Fixtures extend the future end and append new records, including an overlap starting at `T`. A real-data `s_1` prefix build matches historical origin rows and past alarm and transition evidence. |
| Partition and cohort integrity | Pass | Every labeled target stays within its partition. All five machines appear in train, validation and test. The two-origin difference is traced to the specified overlap policy. |
| Reproducibility | Pass | Two clean builds from the isolated pinned environment each passed 14 tests. The 25 Parquet, report, CSV, JSON and figure artifacts have identical hashes. All nine DuckDB tables are logically identical. The database container and each build's timestamped manifest have their own hashes. |
| PyPI install and Windows/macOS execution | Not run | PyPI resolution was unavailable in this environment. The Linux reference environment was installed independently using cached Conda archives and matches all 15 pinned package versions. |
| Model training, web, Copilot and release validations | Not run | Scheduled after the respective approval gates. |

The initial suite found an overlap-flag defect on the first row of each machine because of SQL null semantics. Fixing it restored the audited 30 overlapping later rows and made the wider-mask comparison exact. An intermediate reproducibility check found sub-microsecond alarm total differences from floating-point accumulation. The final EDA sums integer ticks before conversion. Both final builds pass the full suite.

## Deliverables and exact run steps

- [Python entry point](../analytics/gate_a.py), [input contract](../analytics/ingest.py), and [UTC interval, hourly and origin SQL](../analytics/sql/).
- [Data card](10_DATA_CARD.md), [feature and target contract](11_FEATURE_TARGETS.md), [decision log](DECISIONS.md), and [environment instructions](../README.md#working-with-the-project).
- [QA report](../data/processed/gate-a-v1/QA.md), [EDA with figures](../data/processed/gate-a-v1/EDA.md), [coverage heatmap](../data/processed/gate-a-v1/coverage.png), and [artifact manifest and schema](../data/processed/gate-a-v1/manifest.json).
- [Boundary and leakage tests](../tests/test_clock_pipeline.py) and [full-bundle tests](../tests/test_gate_a_bundle.py).

From the repository root with the pinned Python environment active, use a fresh output path for a replay of the build. The default reviewed bundle is under `data/processed/gate-a-v1/`.

```bash
python -m analytics.gate_a --output data/processed/gate-a-v1-rerun
PIADE_GATE_A_OUTPUT=data/processed/gate-a-v1-rerun python -m unittest discover -s tests -v
```

The repository is the existing dedicated Showcase 02 checkout. Read-only inspection found the portfolio’s Astro/Vercel conventions and Showcase 01’s local Python/DuckDB conventions. Node and npm were absent from `PATH` on the analytics host. The two raw CSVs are already tracked in the initial commit. The workspace ignore rule covers future inputs and local artifacts. The existing tracking and the unrelated sidecar deletions require review before release. [Workspace decision](DECISIONS.md#workspace-and-source-control)

## Approval decision

Approve the data for an **idealized historical benchmark** if interval states can be treated as observable from their recorded start in the replay. Closure-only availability retains 615 of 29,078 eligible origins (2.11%). That is substantial attrition and makes a live utility claim premature without timestamped message delivery and machine-state semantics. If approved, Gate B can freeze the chronological protocol, compare prevalence and persistence with fitted candidates, and assess utility on the locked test split.
