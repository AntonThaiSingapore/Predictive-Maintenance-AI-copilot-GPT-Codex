# Repository instructions for Codex · Operational downtime risk forecasting

## Mission
Build a professional historical-replay prototype for industrial downtime-risk forecasting and an evidence-grounded Industrial AI Copilot. Follow the numbered specifications in `docs/` and the implementation gates in `CODEX_START_PROMPT.md`.

## Non-negotiable constraints
- Inspect the existing workspace, Git status, package conventions and deployment configuration first. Preserve existing Showcase 01 and portfolio behavior; do not overwrite unrelated files or change domains.
- Never edit, silently replace, or commit raw CSVs by default. Resolve paths, calculate hashes, and compare with `docs/02_DATASET_AUDIT.md`. Report any difference. Keep original user specification unchanged under `source/`.
- The audited CSVs and time-safe data specification take precedence over unsupported assumptions in the original notes. If documents conflict, stop at the relevant gate and record a decision; do not silently improvise.
- Do not use published hourly aggregates for the primary forecasting features/labels. Reconstruct wall-clock hours; keep gaps, overlap flags and availability rules. No future information in predictions, explanations or Copilot context.
- Use UTC, explicit prediction origins and machine-specific history. No row-based shift pretending to be a fixed clock-hour lag. No random train/test split, full-dataset preprocessing, synthetic training data, or test-driven tuning.
- Distinguish observations, model outputs, hypotheses and simulated scenarios. Do not map anonymized alarms to specific mechanical faults without verified OEM evidence. Do not claim RUL, true component-failure prediction, verified diagnosis or operational savings.
- No PLC/SCADA write access, control actions, maintenance execution or autonomous work orders. Copilot tools are typed, read-only, bounded and time-scoped. No unrestricted SQL, shell, URL fetching or arbitrary data access.
- Secrets server-side only; no credentials in Git, browser bundle or logs. Do not provision paid infrastructure, publish a new public repository, push to GitHub, deploy production or change DNS without owner approval. Do not enable paid LLM usage without owner approval.
- Prefer reproducible offline training and a lightweight Vercel replay deployment. Pin compatible packages, document setup, lock dependencies, version artifacts, and test clean rebuilds.
- Use evidence and measured metrics; never invent numbers, screenshots, citations or deployment status. Report blockers and failed tests explicitly.

## Working agreement
Keep changes modular, explain the industrial reason for each ML choice, and maintain a concise decision log with alternatives and consequences. At every gate deliver the actual files, checks, results, remaining risks and next action. Pause at the stated approval gates. Keep a reproducible audit trail and update README/model card/data card to reflect what was actually implemented.
