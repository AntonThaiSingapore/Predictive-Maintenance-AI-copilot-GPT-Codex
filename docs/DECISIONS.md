# Engineering decision log

## Workspace and source control

**Gate A decision** · Place the analytics package, test suite and Python lock in the existing dedicated case-study checkout. `main` began clean at `bf3a534` with a configured remote. The sibling portfolio uses Astro and a Vercel static deployment. Showcase 01 uses a local Python/DuckDB analytics pipeline and a static export. The owner still decides repository visibility, release routing and any portfolio integration.

**Alternative** · Put a web application into the portfolio checkout. A standalone analytics package supports local work without mixing case-study artifacts with that site's deployment. Use `web/` only after Gate C is approved.

**History** · Both CSVs and their Windows `Zone.Identifier` sidecars are already in the initial commit. Gate A adds ignore rules for future untracked inputs and local generated files. The existing commit and index retain the raw entries. The sidecar deletions appeared in the working tree independently of the pipeline. Both supplied CSV hashes and the source note hash still match the audit. Before any release, the owner must decide how to remove raw files from future tracked snapshots and handle already-shared history, if applicable.

## Interval and overlap arithmetic

**Gate A decision** · Use exact 100 ns endpoint ticks, union coverage and actual overlap-portion quarantine. Conflict detection only changes a clock hour when the conflicting intervals intersect it. An event appended at or after `T` leaves the earlier hour unchanged.

**Alternative** · The preliminary counts are reproducible with a mask covering the entire later overlapping row. It flags six buckets. The actual conflict occupies three. Three restored coverage-qualified buckets add one training negative and one test negative. The rule follows the engineering contract. Keep this decision visible for owner review before fitting. The 600-second label, coverage tolerance and cutoffs follow the contract. [Reconciliation](../data/processed/gate-a-v1/QA.md)

**Precision** · Exact tick arithmetic yields 866 elapsed discrepancies above 1 ms. The audit's pandas float parsing gives 1,714 on the same bytes. Both have zero discrepancies above 2 ms. The exact representation controls time thresholds and prevents a parser's floating-point rounding from filling a gap or moving a boundary.

## Evidence availability

**Gate A decision** · Reconstruct an idealized replay with state changes visible at interval start and durations accrued by the origin. Use complete prior-hour coverage and recent operation for eligibility. Check future coverage in the label table only.

**Alternative** · When the event record is available only at interval close, 615 of the 29,078 primary eligible origins qualify. That alternative remains an explicit availability sensitivity. Actual publication latency and update semantics are unknown. Anton Thai approved event-at-start availability for the Gate B historical benchmark.

## Modeling inputs and time periods

**Gate A decision** · Keep core features centered on recent operation, stop recurrence, alarm exposure, state transitions and quality. Keep unknown histories nullable and make coverage explicit. The original start-hour aggregate file feeds reconciliation. Archived `speed` and cumulative counters remain descriptive until their runtime semantics are verified.

**Alternative** · Optional alarm-code encoding and machine identity can be evaluated after Gate A with train-only vocabularies or encoders. Prevalence and gap summaries describe feasibility. The frozen split ends at the exclusive partition boundaries specified in the ML plan.

## Model selection and alert operating point

**Gate B decision** · The training-fold winner is regularized logistic regression with trailing history and machine ID. Its mean fold AP was 0.5330. The best XGBoost candidate reached 0.5261, and the best logistic without machine ID reached 0.5193. The frozen model can condition on the five known machines. Independent leave-one-machine-out runs quantify the effect of a previously unseen unit.

**Alternative** · XGBoost had slightly higher AP on the final test. The prespecified selection uses training folds and preserves a consistent locked-test estimate. The July–August policy yields a single 30.804% cutoff. The fleet-level test passes the utility gate, and the same cutoff on `s_2` produces 29.09 false alerts per 100 evaluable hours. Reconsidering the operating policy would require new evaluation data. [Frozen protocol](13_GATE_B_PROTOCOL.md) · [Gate B results](14_GATE_B_REVIEW.md)

**Evidence and anomaly scores** · Explain the selected logistic model with additive contributions around transformed training means. Keep outcome fields in a retrospective artifact. Use separate Isolation Forest scores to explore unusual operating combinations against a reference of past-eligible training rows. The anomaly cutoff describes a validation percentile and cannot establish a physical failure.

## Replay packaging and Copilot mode

**Gate C decision** · Keep the Next.js app under `web/`. Store versioned gzip JSON shards by machine and UTC day. Export the full held-out origin grid, bounded past evidence, and a separate retrospective outcome store. Request-time work verifies files, joins nearby days and clips timelines. Python handles reconstruction, fitting and artifact generation offline. Bundled local fonts and figures keep the replay independent of external browser assets.

**Alternative** · A database or a full raw telemetry payload could support more flexible exploratory queries. Daily files and a small private cache suit the bounded replay and keep the tool surface small. A Vercel preview still needs the release checks in Gate D.

## Case-study revision

Use generic production-dataset wording in the case study and keep a dedicated provenance link for shared source evidence. Describe the model as short-horizon operational downtime risk forecasting. Display longer-horizon label support and machine-specific cutoff results as follow-up evidence. A local-only free provider can plan a view or order references within the same scoped Copilot. Continue using the frozen historical alert policy given the candidate's lower fleet recall. [Revision measurements and rationale](19_DOWNTIME_REVIEW.md)

**Copilot decision** · Use a deterministic briefing behind the same bounded evidence calls. The optional provider port can order established references and is exercised with test stubs. Approved provider credentials and a durable paid-use budget would be separate release work. The code comments describe the serving boundary, and the teaching material covers the earlier frozen stages. [File guide](16_FILE_GUIDE.md) · [Learner walkthrough](17_LEARNER_GUIDE.md)
