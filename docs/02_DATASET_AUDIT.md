# 02 | Dataset audit and feasibility decision

**Audit date:** 12 December 2026 · **Basis:** full attached CSVs, not a sample. No model training performed.

## 1. Inputs and provenance
| File | Bytes | Data rows × columns | SHA-256 |
| --- | ---: | --- | --- |
| raw_data.csv | 49,342,406 | 429,394 × 10 | b52561a399d714aa3b084520d6bf86d66c1d2f010fc8cbe1d85b2332806fcb72 |
| sequences_1h_data.csv | 11,663,660 | 23,376 × 164 | 3488092fa9ec552967f8851df25c1d51fefa60be21091d4bfca342ed4c002691 |
| PIADE_Dataset_Technical_Specification.md | 10,711 | Documentation | e7dd58e434f3ed116e5d2f054a1eb63945fb719ce5a9fcdbb7b3fffaca48b |

Publisher metadata: Tosato, Convento, Masiero, Susto & Beghi (2022), PIADE, https://doi.org/10.5281/zenodo.7071747; concept DOI https://doi.org/10.5281/zenodo.7071746. The University of Padua mirror https://researchdata.cab.unipd.it/1459/ confirms raw schema, five machines, hourly feature types, VIR2EM context and CC BY 4.0 for both CSVs. The uploaded bytes were not compared with downloaded publisher files. The user's specification describes gable-top carton FFS equipment; exact models, products and functional alarm meanings are not verified in the supplied data. Cite sources and distinguish supplied context from proven data.

## 2. Observed fleet coverage
| Machine | Raw interval rows | Published hourly rows | First published hour (UTC) | Last published hour (UTC) |
| --- | ---: | ---: | --- | --- |
| s_1 | 127,676 | 8,973 | 2020-01-01 14:00 | 2021-12-31 13:00 |
| s_2 | 69,765 | 2,725 | 2020-06-17 08:00 | 2021-12-31 07:00 |
| s_3 | 34,454 | 2,976 | 2020-10-07 12:00 | 2022-01-01 23:00 |
| s_4 | 96,644 | 3,959 | 2020-01-01 01:00 | 2022-01-01 23:00 |
| s_5 | 100,855 | 4,743 | 2020-01-20 08:00 | 2022-01-01 12:00 |

Raw rows by operational state: production 146,795; performance_loss 118,584; downtime 92,084; idle 50,149; scheduled_downtime 21,782. These are interval counts, not hours or independent failures.

## 3. Quality findings
| Check | Measured result | Implication |
| --- | --- | --- |
| Raw nulls / duplicate rows / duplicate machine-start keys | 0 / 0 / 0 | Good basic integrity |
| Raw invalid endpoint order | 0 | All end > start |
| ISO timestamp versus numeric start | 0 mismatches >1 ms | Parse UTC |
| elapsed versus end-start | 0 errors >2 ms; 1,714 just above 1 ms, max discrepancy ~1.0005 ms | Precision/rounding; 2 ms tolerance |
| Adjacent interval gaps | 1,719 >1 second; max ~342.6 days | No continuous logging assumption |
| Adjacent interval overlaps | 6 >1 second, affecting 6 machine-hours; running max identifies 30 overlapping later rows in same 6 hours | Quarantine affected buckets, including nested overlaps |
| Counter declines | pi: 85; po: 82 (within machine, sorted) | Reset/rollover/semantics unresolved; exclude counter-derived yields from core |
| Published hourly duplicate keys / non-alarm nulls | 0 / 0 | Good basic key integrity |
| Hourly alarm columns | 130; missing raw codes A_000, A_014, A_025 | Discover schema; no assumed contiguous alarm list |
| Alarm-cell nulls | 1,473,246 of 3,038,880 (48.48%) | Machine-specific missingness: each machine/column is fully missing or fully populated. Applicability is plausible, not established. |
| Published state fractions | All sum to 1 within floating point tolerance | Not evidence of full clock-hour coverage |
| count_sum versus alarm-column sum (skip nulls) | 0 mismatches | Internal consistency |
| Consecutive published hours | 17,668 of 23,371 within-machine adjacent pairs | 5,703 pairs are nonconsecutive; don't use next row as next hour |
| Published downtime selection | All 23,376 have positive %downtime; 388 have zero %production | Selection bias; cannot call this a pure active-production sample |
| Start-hour raw keys | 36,860; all published 23,376 keys match | Published 63.4% of start buckets, not all observed time |
| Cross-hour intervals | 34,792 with end after start-hour boundary | Need causal clipping |

### Reconciliation
For all 23,376 published machine-hour keys, the five state fractions match summing raw elapsed by the hour in which an interval **starts**, dividing by total elapsed of all intervals starting in that hour (tolerance 1e-6). The published fractions are therefore not guaranteed to describe actual elapsed time within the fixed clock hour. An interval starting before T can include future duration after T. A model trained on these values could leak future data even with correct row splitting.

The original specification's stated 163 columns, contiguous intervals, precise active-production filter and functional alarm assignments are not supported as written. The measured file has 164 columns (2 keys + 5 fractions + 1 change count + 25 transitions + 1 sum + 130 alarms). The exact selection algorithm is not established by this audit. Every published row has nonzero downtime; do not treat missing hours as normal.

## 4. Preliminary wall-clock target feasibility
Reconstruction: split each interval across UTC hour boundaries using numeric endpoints and sum observed seconds by state; exclude all hours touched by interval overlaps detected using prior maximum end; require total observed coverage between 3,599 and 3,600.001 seconds. Treat absent buckets as unobserved, never zero downtime. Preliminary observed buckets: 45,625; coverage-qualified buckets: 42,241. Another 31,154 machine-hour buckets within individual first-to-last observed spans have no interval touching them.

At prediction origin T, require previous hour [T−1h,T) coverage-qualified and at least 600 seconds of production + performance_loss; next hour [T,T+1h) must be coverage-qualified to evaluate a label. Label is 1 when actual downtime seconds in the next hour ≥600. This is **downtime burden**, not incident onset; can include continuation of an ongoing stop. Do not require future production to define prediction eligibility. Future coverage is used only to decide if a label is observable, not as a feature or live eligibility criterion.

| Machine | Eligible labeled origins | Positives | Positive rate |
| --- | ---: | ---: | ---: |
| s_1 | 10,785 | 2,754 | 25.54% |
| s_2 | 2,703 | 1,207 | 44.65% |
| s_3 | 3,670 | 558 | 15.20% |
| s_4 | 4,793 | 475 | 9.91% |
| s_5 | 6,359 | 531 | 8.35% |
| Total | 28,310 | 5,525 | 19.52% |

| Fixed threshold in next hour | Positives | Rate (same 28,310 origins) |
| --- | ---: | ---: |
| ≥5 minutes | 10,441 | 36.88% |
| ≥10 minutes | 5,525 | 19.52% |
| ≥15 minutes | 2,951 | 10.42% |
| ≥20 minutes | 1,642 | 5.80% |
| ≥30 minutes | 630 | 2.23% |

The ten-minute cutoff is a proposed business threshold, not a manufacturer standard. Final pipeline must reproduce these preliminary counts within explained differences (e.g. stricter clock-hour QA). Additional feature eligibility rules can change modeling cohort; document attrition. The following proposed fixed split is feasible before optional feature filtering:
| Partition (label fully within range, UTC) | Eligible | Positives | Rate |
| --- | ---: | ---: | ---: |
| Train: before 2021-05-01 | 14,571 | 2,844 | 19.52% |
| Validation: 2021-05-01 to before 2021-09-01 | 6,541 | 1,361 | 20.81% |
| Test: 2021-09-01 to before 2022-01-03 | 7,198 | 1,320 | 18.34% |

All five machines appear in each split. Dataset prevalence was inspected, including dates that will be the test split, for feasibility only; this is not an entirely unseen prospective dataset. Freeze cutoffs and modeling choices before fitting, and do not inspect test performance until model/threshold lock. Validate with future new data for any industrial deployment.

## 5. Verdict and next actions
**Conditional GO** for one-hour operational downtime-risk classification and anomaly exploration, with leakage-safe reconstruction and human-in-the-loop Copilot. NO-GO for confirmed component failure/RUL, true causal fault identification, live monitoring claims, or verified cost savings. No vibration, temperature, pressure or actual maintenance action fields are present. Record latency/telemetry availability is unknown. Reconstructing clipped intervals assumes states and transitions are available as they occur; a real deployment must validate that assumption. Verify counter semantics and alarm meanings with the OEM before any stronger interpretation.

EDA still required in Codex: distributions, observed coverage by machine/date, alarm Pareto by starts and minutes, transition rates, repeated-stop durations, temporal trends, drift, target prevalence by split/machine, missingness and correlations. Publish data quality report and examples rather than imply model performance is already known.
