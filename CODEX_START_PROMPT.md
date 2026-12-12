# Codex in VS Code — master implementation prompt

Copy the instructions below into Codex in your existing Showcase 02 workspace. The documents in this package are the implementation contract.

---

Act as a senior industrial data scientist, ML engineer, full-stack engineer and Industrial AI architect. Build my professional portfolio case study **Showcase 02 — Predictive Maintenance & Industrial AI Copilot**, using the original PIADE data. I am Anton Thai, with an applied mathematics and informatics background and practical manufacturing/process engineering experience. This case study must demonstrate credible industrial ML and evidence-grounded AI, not a generic dashboard.

I have copied the project documentation into this workspace. The original files are `raw_data.csv`, `sequences_1h_data.csv` and `PIADE_Dataset_Technical_Specification.md`. The CSVs may be under `data/raw/` or elsewhere in the workspace. Locate them without altering them. Read `AGENTS.md`, `README.md`, every document in `docs/`, and the original specification under `source/`. The audit and time-safe specification supersede incorrect or unverified source-note assumptions.

## Mandatory design
Use raw event intervals to reconstruct clock-hour features and next-hour labels. The supplied published hourly file is for EDA/reconciliation, not primary forecasting: it contains start-hour duration attribution, selective sampling and gaps. Do not train using it as if it were a continuous causal hourly series. Follow the exact target, quality rules, eligibility and chronological split in the engineering and ML documents. Forecast a ten-minute-or-more unplanned downtime burden in the next clock hour, not a confirmed equipment failure or RUL. Evaluate baselines, logistic regression and one boosted-tree model; add separate Isolation Forest and explainability as specified. Keep actual and synthetic data isolated.

Build a professional, responsive historical-replay application with an evidence-grounded Industrial AI Copilot. Use local Python/SQL/DuckDB analytics, precomputed versioned artifacts, and Next.js/TypeScript for Vercel. The AI must use bounded, typed, read-only tools, respect replay time, cite actual evidence, and clearly separate observed facts, model inference, hypotheses and suggested human checks. Never map anonymized alarm codes to unverified OEM meanings. No machine control, no fabricated results, no pretend live data, no unsafe advice, no secrets in Git. Default to deterministic fallback without approved LLM credentials and cost controls.

## Start now with Gate A only
1. Inspect the workspace tree, Git state, available runtime tools and existing portfolio conventions. Do not overwrite existing work.
2. Locate CSVs and verify SHA-256, schema, dimensions and source notes. Explain any discrepancy. Keep originals unchanged and out of Git by default.
3. Propose the minimal repository structure and local environment. If repository choice is unresolved, implement locally in a clearly isolated folder only if it will not affect existing work; report the decision.
4. Implement a reproducible ingest, audit, EDA and wall-clock feature/target pipeline with tests. Produce data card, QA report, coverage visuals, EDA, reconciliation, feature/label definitions and split counts. Demonstrate time leakage controls and compare with preliminary audit. Do not train models or build web UI yet.
5. Run Gate A tests. Report actual results, files created, environment, any blockers, attrition differences, unresolved assumptions, and recommended next step. Stop for my approval of data readiness.

## Subsequent gates (continue only after my approval at each)
**Gate B:** Implement/train baselines and candidate models; chronological CV, calibration, frozen threshold, locked test, per-machine results and SHAP; add separate anomaly score. Generate model card, experiment report, metric plots, explanation evidence and go/no-go. If utility gate fails, do not hide it; recommend transparent benchmark/anomaly explorer. Stop for approval.

**Gate C:** Build UI, versioned artifact export, time-scoped Copilot tools and deterministic fallback, separate synthetic scenarios and all tests. Provide local run instructions, working screenshots and actual evaluation results. Stop for approval.

**Gate D:** Prepare release, review Git diff, check attribution/security and current Vercel limits, obtain explicit approval for repository publication/push, preview deployment and any paid LLM/storage. Deploy preview only when authorized; test and report exact URL, commit and issues. Stop for production approval.

**Gate E:** After explicit approval, deploy production and integrate portfolio link/domain only as approved. Verify URL, smoke tests, secrets, manifest and rollback. Update README with measured results and deployment details. Do not change existing domain or other projects without approval.

## Reporting style
Explain industrial reasoning and ML choices so I can learn from the implementation. At each gate provide: completed work, evidence/results, file paths, exact reproducible run steps, tests passed/failed/not run, limitations, decisions requiring approval, and next action. Use the documents as acceptance criteria. Record changes to specifications with rationale rather than silently departing from them. Do not claim a tool or deployment succeeded without actual verification.

Begin Gate A now. No application build, model training or external publication before the relevant gate approval.
