# Learn the program by following one replay hour

The question is practical. Given what we know about a packaging machine at time `T`, how likely is at least ten minutes of logged unplanned downtime in the next clock hour? This guide follows the data through the analytics, the model and the web page. Use the [file guide](16_FILE_GUIDE.md) to find any function.

```mermaid
flowchart LR
    Raw[Raw production intervals] --> A[DuckDB UTC reconstruction]
    Published[Published hourly CSV] --> Audit[Reconciliation and EDA]
    A --> Audit
    A --> Features[Past-only features at T]
    A --> Labels[Next-hour outcomes]
    Features --> Fit[Chronological fit and freeze]
    Labels --> Fit
    Fit --> Replay[Versioned replay snapshot]
    Labels --> Retro[Retrospective outcome store]
    Replay --> UI[Fleet, machine and forecast views]
    Replay --> Tools[Scoped evidence tools]
    Tools --> Chat[Cited Copilot briefing]
    Retro --> Reveal[Explicit outcome reveal]
```

## 1. Start with two raw event rows

Open [the first raw row for the `s_1` gap](../data/raw/raw_data.csv#L116276). Its human-readable start is 4 November 2021 at 22:11:10.798 UTC. The `elapsed` field is 900,000 milliseconds. Divide by 1,000 to get 900 seconds, then add 15 minutes to reach 22:26:10.798. The next source row starts on 5 November at 00:33:36.249. The full 23:00 UTC hour falls between those intervals. It has zero recorded coverage and unknown state durations. The hourly CSV supplies no row for that hour.

Intervals can also cross a UTC boundary. For `s_3` on 17 November at 19:00 UTC, the published file reports 100% downtime because the only interval that started in that bucket was a stop. Only 0.055 seconds of that stop fell in the clock hour. Gate A clips the intervals to get the elapsed time the hour actually contains. This is the reason the two CSVs have different roles. [Audit and reconciliation](../data/processed/gate-a-v1/QA.md) · [Clock reconstruction](../analytics/sql/02_hours.sql)

Think of the hour as an interval with the start included and the end excluded. At `T`, an event that starts exactly at `T` belongs to the target hour. An event already in progress contributes its observed time up to `T`. A period without a row stays unknown. Overlapping records can report conflicting states for the same seconds, so the union counts each second once and the hour's state totals are withheld.

## 2. Make features and outcomes with different clocks

The origin table describes `[T−1h,T)` and earlier history for the same machine. It includes observed state minutes, alarm starts and active time, stop counts, and exact three-, six- and 24-hour trailing summaries. Clock lags use machine and timestamp keys, so a gap cannot turn a row from yesterday into the previous hour. [Origin SQL](../analytics/sql/03_origins.sql)

The model can score when the preceding hour has at least 3,599 covered seconds, no overlap, and at least 600 seconds of production plus performance loss. A target is `1` when at least 600 downtime seconds are observed in `[T,T+1h)` and that target hour qualifies. An unavailable target stays null. The two concepts serve different decisions. Past data controls score eligibility. Later evidence controls whether the score can be evaluated.

## 3. Compare in chronological order

Start with the training prevalence and the preceding hour's downtime. These baselines show whether a more complicated model contributes beyond common operating patterns. Logistic regression offers additive log-odds contributions. XGBoost can combine features nonlinearly. Expanding folds fit each candidate using data from before its validation period. Each fold learns its own medians, scaling, categories and coefficients. [Model pipeline](../analytics/ml/models.py) · [Frozen protocol](13_GATE_B_PROTOCOL.md)

Logistic won the training-fold comparison on this dataset. May–June 2021 was used to calibrate the model score to a probability. July–August chose the highest-recall cutoff within ten false alerts per 100 evaluable hours. Model parameters, data hashes and the cutoff were then frozen. September through the end of the holdout measured performance. The app uses that same historical probability and cutoff.

Average precision summarizes the ranking of positive hours. Brier score measures the squared probability error and is lower when probabilities better match outcomes. Recall is the fraction of positive outcomes flagged. A machine that alerts frequently consumes maintenance attention, which is why we report false alerts per 100 eligible hours with known labels. [Measured results](14_GATE_B_REVIEW.md)

Linear SHAP adds feature effects around the training reference to recover the raw log-odds. The sigmoid calibration step produces the displayed probability. The unusualness score comes from an independently fitted Isolation Forest. It measures unusual combinations of past inputs relative to training. A physical diagnosis needs additional evidence.

## 4. Follow the default forecast through the web code

The default view opens `s_2` at **18 September 2021, 12:00 UTC**. The export selected the earliest held-out origin with forecasts for all five machines and at least one alert. `s_2` shows a **55.5%** calibrated chance of the next-hour burden at a **30.804%** threshold. The date and result come from frozen artifacts. [Export entry point](../analytics/gate_c.py)

1. The browser loads `ReplayPage`, which calls `snapshot` for the selected origin. `ReplayConsole` handles a new machine or date by requesting a replacement snapshot. The server uses `exactOrigin`, so an unavailable hour never inherits someone else's score. [Page](../web/src/app/page.tsx) · [Replay logic](../web/src/server/replay.ts)
2. `readDay` finds the compressed daily shard using the validated machine and UTC date. The private store checks its size and SHA-256. `pastHours` uses the hours ending at `T` and earlier. The state chart draws the available fragments of each hour and shows unknown state time as patterned space. [Store](../web/src/server/store.ts) · [Machine panels](../web/src/components/MachinePanel.tsx)
3. Load the raw event timeline. `clipFragments` merges adjacent day pieces with the same interval ID, clips them to the requested bounds and hides an in-progress end. The tuple uses tick offsets measured from an epoch near the replay, so JavaScript can compare them as exact integers. [Timeline code](../web/src/server/timeline.ts)
4. Ask Copilot “What drives the forecast?” The route validates the question and replay mode. The orchestrator calls the exact risk, past summary and local explanation tools. Each reference carries units, date range and source version. The evidence validator checks the scope before the React panel renders the briefing. [Copilot route](../web/src/app/api/copilot/route.ts) · [Evidence tools](../web/src/server/tools.ts)
5. Press **Reveal next-hour outcome** to see the retrospective target. The browser calls a different route and stores the result in that panel. The Copilot's request contains only the question and its historical scope. [Outcome reader](../web/src/server/retrospective.ts)

## 5. Run and verify the stages

From the repository root, use the pinned Python environment and a local Node 22.24.0 installation. A reviewed bundle already in the workspace can be reused. Each rebuild uses a new output location. [Installation and commands](../README.md)

```bash
python -m analytics.gate_c
cd web
npm ci
npm run dev
```

Open the localhost address printed by Next.js. Change to `s_2` at 1 September 2021, 01:00 UTC to see a genuine abstention. Ask about a future actual outcome to see the evidence boundary. Open Scenarios and compare a fictional missing-data window. Its timeline has fictional minutes and no model probability.

Run `npm run test` to verify the fixed Copilot questions and the event-cutoff fixture. Run `npm run build` before the browser suite to exercise production behavior. The Python export suite compares all 7,426 served probabilities with Gate B and checks that the outcome store holds 7,199 known targets. [Web tests](../web/tests/) · [Export test](../tests/gate_c/test_export.py)

The sealed analytics are easiest to learn through their existing reports and the source functions in the file guide. The inline comments explain the integration boundaries where mistakes are most consequential, including the evidence clock, model artifact integrity and the distinction between historical forecasts and revealed outcomes.

## 6. Try the guided demonstration

Open **Guided Demo** from the app. The steps link directly to the same historical forecast, its SHAP contributions, the Copilot, the retrospective outcome and an origin with an unobserved previous hour. The final step connects the machine-level alert trade-off to a savings simulation with editable assumptions. [Demonstration and follow-up analyses](19_DOWNTIME_REVIEW.md)
