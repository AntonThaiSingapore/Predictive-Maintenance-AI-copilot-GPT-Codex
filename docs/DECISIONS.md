# Engineering decision log

## Workspace and source control

**Gate A decision** · Place the analytics package, test suite and Python lock in the existing dedicated Showcase 02 checkout. `main` began clean at `bf3a534` with a configured Showcase 02 remote. The sibling portfolio uses Astro and a Vercel static deployment. Showcase 01 uses a local Python/DuckDB analytics pipeline and a static export. The owner still decides repository visibility, release routing and any portfolio integration.

**Alternative** · Put a web application into the portfolio checkout. A standalone analytics package supports local work without mixing the Showcase 02 artifacts with that site's deployment. Use `web/` only after Gate C is approved.

**History** · Both CSVs and their Windows `Zone.Identifier` sidecars are already in the initial commit. Gate A adds ignore rules for future untracked inputs and local generated files. The existing commit and index retain the raw entries. The sidecar deletions appeared in the working tree independently of the pipeline. Both supplied CSV hashes and the source note hash still match the audit. Before any release, the owner must decide how to remove raw files from future tracked snapshots and handle already-shared history, if applicable.

## Interval and overlap arithmetic

**Gate A decision** · Use exact 100 ns endpoint ticks, union coverage and actual overlap-portion quarantine. Conflict detection only changes a clock hour when the conflicting intervals intersect it. An event appended at or after `T` leaves the earlier hour unchanged.

**Alternative** · The preliminary counts are reproducible with a mask covering the entire later overlapping row. It flags six buckets. The actual conflict occupies three. Three restored coverage-qualified buckets add one training negative and one test negative. The rule follows the engineering contract. Keep this decision visible for owner review before fitting. The 600-second label, coverage tolerance and cutoffs follow the contract. [Reconciliation](../data/processed/gate-a-v1/QA.md)

**Precision** · Exact tick arithmetic yields 866 elapsed discrepancies above 1 ms. The audit's pandas float parsing gives 1,714 on the same bytes. Both have zero discrepancies above 2 ms. The exact representation controls time thresholds and prevents a parser's floating-point rounding from filling a gap or moving a boundary.

## Evidence availability

**Gate A decision** · Reconstruct an idealized replay with state changes visible at interval start and durations accrued by the origin. Use complete prior-hour coverage and recent operation for eligibility. Check future coverage in the label table only.

**Alternative** · When the event record is available only at interval close, 615 of the 29,078 primary eligible origins qualify. That alternative remains an explicit availability sensitivity. Actual publication latency and update semantics are unknown. Owner approval is needed to use the event-at-start assumption for the Gate B historical benchmark.

## Modeling inputs and time periods

**Gate A decision** · Keep core features centered on recent operation, stop recurrence, alarm exposure, state transitions and quality. Keep unknown histories nullable and make coverage explicit. The original start-hour aggregate file feeds reconciliation. Archived `speed` and cumulative counters remain descriptive until their runtime semantics are verified.

**Alternative** · Optional alarm-code encoding and machine identity can be evaluated after Gate A with train-only vocabularies or encoders. Prevalence and gap summaries describe feasibility. The frozen split ends at the exclusive partition boundaries specified in the ML plan.
