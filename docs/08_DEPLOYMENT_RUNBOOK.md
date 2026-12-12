# 08 | Deployment, security and release runbook

## 1. Workspace and source control
Inspect existing VS Code workspace, Git remotes, branch status and antonthai.dev app structure. Propose either an isolated new repo or a showcase within the existing portfolio; preferred default is isolated case-study app/repository to avoid breaking Showcase 01, but owner chooses. Suggested repository/project slug: anton-thai-showcase-02 (not created). Create a feature branch only after local structure is agreed. Keep documentation, pipeline, app, tests, lockfiles and reproducible artifact manifest versioned. Ignore raw CSVs, local DuckDB/Parquet, virtual environments, local credentials and transient build output. Commit compact approved derived assets only if sizes appropriate and CC BY attribution retained. No raw-file redistribution necessary; include original source links and hashes.

## 2. Local build
Codex should provide exact Windows PowerShell setup instructions based on chosen packages and actual folder layout: install Python environment and Node dependencies, validate source paths, run audit, create features/targets, train/evaluate, export artifacts, run app and execute tests. Document exact versions and reproducible entrypoints after implementation; no executable commands are included in this design package. Separate local training from web build. Train artifacts only once per documented version; deployment should not need the full raw data or a GPU.

## 3. Hosting design
Use Vercel for Next.js replay app. Check current plan limits, function bundle, request size/duration and output tracing before configuring. Static chart artifacts and compact bounded server-side evidence are preferred. For larger assets, propose object storage only if necessary and owner approves cost/access. No Redis or hosted database needed by default. Vercel references:
- https://vercel.com/docs/functions/limitations
- https://vercel.com/docs/limits
- https://vercel.com/kb/guide/ai-gateway-and-ai-sdk

## 4. Configuration and credentials
Use environment names chosen and documented by implementation, e.g. AI_PROVIDER, AI_MODEL, provider-specific server API key, COPILOT_ENABLED, budget/rate policy, approved origin if needed. Never commit actual values, expose them in client-prefixed variables, or print them. Provider/model selection and billing require owner decision. Vercel deployment environments must use correct scoped values (preview vs production). Default AI disabled with deterministic evidence mode; enable generation only with safe cost/rate control and explicit approval. No autonomous tool writes or external data fetching.

## 5. Preview, approval and promotion
1. After local gate C acceptance, show Git diff, tests, data sizes and any unresolved limitations.
2. Ask owner to confirm repository target/visibility, project name, Vercel team, preview deployment permission and whether live AI is approved. Verify remote identity before push.
3. Create or use approved GitHub repo, push reviewed branch, configure approved Vercel project with correct root and build settings. Do not modify other projects.
4. Verify preview URL, real test data and all release checks, including deployed evidence assets and fallback. Record actual commit/deployment IDs. Report costs and failures, not estimated status.
5. Ask for explicit production approval and intended routing. Suggested domain: pdm.antonthai.dev, or link from existing portfolio; neither is assumed approved. DNS changes and portfolio edits are separate owner-authorized actions.
6. Promote approved deployment, verify public URL and links, confirm no secrets and correct data/model versions. Update README and screenshots.

## 6. Rollback and maintenance
Keep previous known-good deployment, release manifest and model version. If issue arises, disable live Copilot first if needed, roll back to approved previous deployment, verify app, log incident and restore through reviewed release. Avoid silently retraining or replacing metrics. Future upgrades require data drift check, chronological evaluation, new model card and owner release approval.

## 7. Release record template
Repository/branch: pending. Commit SHA: pending. Vercel project/team: pending. Preview/production URL: pending. Domain decision: pending. Data/model manifest: pending. Tests: not run. Cost/AI approval: pending. Rollback target: pending. Populate from actual tool/build results only.
