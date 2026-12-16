# Gate C local replay review

**Status** · Local production build and replay acceptance verified. Gate D release preparation awaits approval.

This review records the original Gate C build. The local follow-up adds new case-study wording, a guided demo, a savings simulation, an exploratory alert-policy comparison and an optional free Copilot adapter. [Follow-up review](19_DOWNTIME_REVIEW.md)

## What is available

The Next.js application has four routes for historical replay, model validation, synthetic scenarios and methodology. The replay ranks the five machines at one UTC origin. A selected machine shows past state coverage, coded alarm counts and durations, paginated raw events, probability, frozen alert status, local contributions and a separate unusualness score. The scope is historical test data. The validation page exposes machine-level alert workload alongside the fleet pass.

The Copilot answers through deterministic evidence tools with canonical machine IDs, exact replay origins, a 24-hour lookback limit and a five-call response budget. Its references lead to the observations and frozen model evidence. The forecast tools leave the realized hour in the separate retrospective panel. Five fictional scenarios are available in their own mode. The optional provider interface was exercised only with test stubs. [Copilot question evaluation](18_COPILOT_EVALUATION.md)

The export uses the checksummed Gate A and Gate B bundles. It serves all **7,426** eligible holdout forecasts, **14,700** machine/origin records including abstentions, and event fragments from **105,091** raw intervals. The compressed payload is **4,327,491 bytes** plus its manifest. The default is `s_2` at 18 September 2021, 12:00 UTC, the first all-five scored origin with at least one frozen alert. The export selects that origin from frozen forecasts. [Export manifest](../web/replay-data/manifest.json) · [Exporter](../analytics/gate_c.py)

## Checks and measured evidence

| Check | Status | Evidence |
| --- | --- | --- |
| Clean dependency install and production build | Pass | Node.js 22.24.0, npm 10.9.9, Next.js 16.5.1 and React 19.3.1. A fresh offline `npm ci` installed 43 packages and produced the four application routes and five API routes. |
| Artifact identity and rebuild | Pass | Two offline exports match the payload checksums. Every served probability and alert was compared with Gate B. All outcome shards and event offsets passed contract checks. |
| Predictive and retrospective route separation | Pass | Next.js production traces contain outcome files only for `/api/retrospective`. Replay and chat payloads omit target fields. Explicit reveal uses a separate request and state. |
| Type checking, lint and local server tests | Pass | TypeScript and Biome passed. All 35 Node tests passed, including 27 fixed Copilot questions, mocked provider failures and the request limit. |
| Production browser acceptance | Pass | Five Chromium tests passed. They verify desktop machine and origin switching, gap abstention, invalid origin error, evidence links, raw timeline loading, retrospective reveal, validation assets, keyboard use, a 390 px viewport and scenario isolation. |
| Analytics regressions and export tests | Pass | 14 Gate A, 11 Gate B and four Gate C Python tests passed. The Gate C tests inspect production tracing as well as data. |
| Live LLM and public deployment | Not run | No approved live provider was wired. Publication, deployed bundle and production checks belong to later gates. |
| Windows and macOS execution | Not run | The reference build and browser checks ran on Linux x86-64. The README includes PowerShell commands. |

The initial browser run caught a same-origin mismatch between the framework's normalized URL and the browser's `127.0.0.1` authority. The final request guard checks the actual HTTP authority and still rejects foreign origins. The first trace scan found the framework had included private outcomes alongside predictive assets. Route-specific trace exclusions resolved that finding. The sandbox blocked the default TypeScript child checker and native `npm ci` verification. The final build uses the TypeScript compiler API for production checking, and a permitted local clean install verified the lockfile from cache.

One fresh local production process bound its port in **284 ms**. The first page GET took **284 ms** once bound. The replay JSON took **26 ms**, a deterministic forecast question **20 ms**, explicit retrospective lookup **5 ms**, and a validation PNG **7 ms** on that host. These are local smoke measurements. Hosted startup, traffic and delivery will need separate verification.

## Screenshots from the production-mode browser

- [Desktop fleet replay](screenshots/gate-c-replay-desktop.png) and [mobile layout](screenshots/gate-c-replay-mobile.png)
- [Scoped Copilot answer](screenshots/gate-c-copilot.png)
- [Locked-test validation](screenshots/gate-c-validation.png) and [fictional scenario](screenshots/gate-c-scenarios.png)

## Code comments and learning material

The new Python and TypeScript comments explain source lineage, UTC partitions, observed coverage, final-end clipping, artifact integrity, bounded evidence and the separate outcome request. [File guide](16_FILE_GUIDE.md) lists the source modules and their key functions. [Learner walkthrough](17_LEARNER_GUIDE.md) traces a raw interval and a verified replay origin through the program. The earlier Gate A and Gate B code fingerprints remain the references for their frozen artifacts.

## Reproduce locally

From the repository root, use the pinned Gate B Python environment and Node.js 22.24.0. The [README](../README.md#run-the-gate-c-replay) has bash and PowerShell setup. Skip the export command when reusing the reviewed `web/replay-data` bundle.

```bash
python -m analytics.gate_c
npm --prefix web ci
npm --prefix web run dev
```

For the verified production path, work from `web/`. Install Playwright's Chromium or point `PIADE_CHROMIUM` at a compatible local binary. Set `PIADE_SCREENSHOT_DIR` to capture screenshots during browser checks. To rebuild the export independently, pass a fresh `--output` path and pass that same path as `PIADE_REPLAY_REPRODUCTION` when running the Python export suite.

```bash
npm run lint
npm run typecheck
npm run test
npm run build
npm run test:browser
```

The local Copilot rate cap is process-local. Live provider credentials, shared quota enforcement, release infrastructure and any public preview remain later-gate decisions. Raw CSVs are still tracked in the repository's existing Git history. The app bundle itself contains the checksummed replay projection.

**Owner decision** · Approve Gate D to review the release diff, determine raw-file tracking and history treatment, verify hosting limits and request the specific repository and preview permissions required for release.
