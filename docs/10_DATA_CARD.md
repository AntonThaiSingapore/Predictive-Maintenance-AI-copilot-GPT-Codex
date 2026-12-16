# Production data card

- **Owner** · Anton Thai
- **Pipeline** · `gate-a-v1`
- **Use** · Historical benchmark for next-hour downtime burden on observed industrial packaging machines

## Source and lineage

The production dataset covers five anonymized packaging machines, `s_1` through `s_5`. The supplied event log runs from the first interval starting 1 January 2020 to the last interval ending 2 January 2022, with machine-specific spans and gaps. The supplied notes describe gable-top form-fill-seal equipment. Exact machine series, products, OEM alarm semantics and production practices require independent verification. [Dataset provenance](#attribution) · [Original supplied notes](../source/PIADE_Dataset_Technical_Specification.md)

| Local input | Bytes | Data rows × columns | Role |
| --- | ---: | ---: | --- |
| `data/raw/raw_data.csv` | 49,342,406 | 429,394 × 10 | UTC interval reconstruction, event evidence, features and targets |
| `data/raw/sequences_1h_data.csv` | 11,663,660 | 23,376 × 164 | Published aggregate profiling and reconciliation |
| `source/PIADE_Dataset_Technical_Specification.md` | 10,711 | Documentation | Supplied equipment and dataset context |

All three SHA-256 hashes match the attached audit. The local build records resolved paths, file sizes, schemas and hashes in the manifest. Publisher metadata confirms the dataset and authorship. This check compares local bytes with the audit reference. [Dataset audit](02_DATASET_AUDIT.md) · [Build manifest](../data/processed/gate-a-v1/manifest.json)

## Observation quality

- The raw file has zero null cells, duplicate rows, duplicate machine-start keys, invalid endpoints or elapsed discrepancies above 2 ms. Exact decimal arithmetic finds 866 discrepancies above 1 ms. The preliminary pandas float parse reproduces its count of 1,714 at that threshold.
- There are 1,719 adjacent-row gaps over one second and 1,716 gaps over one second in union coverage. Prior long intervals cover three apparent adjacent discontinuities. The longest union gap is 342.55 days. Running maximum ends find 30 later overlapping rows. Three clock hours contain actual conflict and have state totals withheld.
- The 76,779-hour grid contains 45,625 hours touched by data. There are 42,244 coverage-qualified hours, 3,378 partial hours, three overlap hours and 31,154 unobserved hours. The gap grid preserves absence of evidence explicitly.
- `pi` decreases 85 times and `po` decreases 82 times in machine order. The meanings and timing of counter updates need validation before usage in derived features. `speed` is profiled as an archive observation. The forecast feature contract excludes all three fields.
- All 31,154 unobserved hours lack both a raw `po` snapshot within the hour and a matching hourly extract row. A change between bracketing snapshots cannot be allocated to an individual hour. [Gap output audit](19_DOWNTIME_REVIEW.md#production-output-during-gaps)
- The published fraction calculation matches raw duration attributed to interval start hours at all 23,376 published keys. Every published row has positive downtime share. Of 23,371 within-machine adjacent pairs, 5,703 skip at least one clock hour. There are 1,473,246 missing alarm cells out of 3,038,880. Fully missing machine-code pairs remain unknown.

The original notes' column count of 163, assumption of contiguous records and characterization of the hourly file as purely active-production hours are superseded by the measured schema and event chronology. There are 388 published hours with zero production share. Only opaque coded alarm observations and transitions are used. [Quality and reconciliation report](../data/processed/gate-a-v1/QA.md)

## Modeling cohort

At each boundary `T`, the previous clock hour must have at least 3,599 seconds of coverage, no overlap and at least 600 seconds of production plus performance loss. In the exact following hour, 600 or more observed seconds of the `downtime` state produce a positive outcome when coverage qualifies. Stop continuation counts toward the burden. Of the 29,078 past-eligible origins, 766 have unknown next-hour outcomes. Unknown labels are excluded from evaluation and retained for coverage reporting.

| Machine | Evaluable | Positive | Positive rate |
| --- | ---: | ---: | ---: |
| s_1 | 10,786 | 2,754 | 25.53% |
| s_2 | 2,703 | 1,207 | 44.65% |
| s_3 | 3,671 | 558 | 15.20% |
| s_4 | 4,793 | 475 | 9.91% |
| s_5 | 6,359 | 531 | 8.35% |
| Total | 28,312 | 5,525 | 19.51% |

The different machine prevalences matter for pooled performance and transfer. The feasibility audit includes split-level prevalence. Gate B froze the selected model and alert policy before evaluating the locked test, which contains 7,199 evaluable origins and 227 additional past-eligible origins with unknown outcomes. [Machine and split counts](../data/processed/gate-a-v1/split_counts.csv) · [Gate B review](14_GATE_B_REVIEW.md)

## Intended use and limitations

Anton Thai approved the historical replay assumption that a state and its alarm become visible at interval start. Duration evidence for an ongoing interval stops at the origin. The source supplies final records and does not establish when a live consumer would receive updates. Requiring interval closure by `T` retains 615 of 29,078 past-eligible origins (2.11%). The test split retains 130 of 7,199 evaluable origins under that assumption, including zero for `s_2`. A real installation would need timestamped event delivery and documented update semantics before interpreting this as live forecasting utility.

The outcome is tied to a logged machine state. Establishing component failures, OEM alarm mappings, repair times, remaining useful life, usable production denominators or operational savings requires additional evidence. Gaps and observation availability can change the evaluated population. The machines are the same five units across the primary chronological partitions.

The Gate C application uses a private, checksummed projection of the held-out forecasts and scoped historical evidence. It keeps retrospective outcomes separate and labels the synthetic scenario namespace. [Gate C review](15_GATE_C_REVIEW.md) · [Replay manifest](../web/replay-data/manifest.json)

## Attribution

Tosato, D., Convento, E., Masiero, C., Susto, G. A., and Beghi, A. (2022). *Packaging Industry Anomaly DEtection (PIADE) Dataset*. Zenodo, version 1.0.0. The University of Padua mirror lists both CSVs under CC BY 4.0. This project derives hourly interval intersections, QA flags, aggregate evidence, prediction features and labels. [Zenodo version record](https://zenodo.org/records/7071747) · [University of Padua mirror](https://researchdata.cab.unipd.it/1459/) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
