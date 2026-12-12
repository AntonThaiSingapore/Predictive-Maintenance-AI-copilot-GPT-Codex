# Dataset Technical Specification: PIADE (Packaging Industry Anomaly DEtection)

## 1. Executive Summary & Industrial Context

The **Packaging Industry Anomaly DEtection (PIADE) Dataset** (Tosato et al., 2022; DOI: `10.5281/zenodo.7071747`) captures real-world operational telemetry and fault logs from **five industrial packaging machines** (`s_1` through `s_5`) collected between January 2020 and January 2022 under the European Commission / Regione Veneto **VIR2EM** project (*Virtualization and Remotization for Resilient and Efficient Manufacturing*).

* **Equipment Type & Manufacturer:** Automatic **Gable-Top Carton Form-Fill-Seal (FFS) packaging machines** manufactured by **Galdi S.r.l.** (e.g., RG270 / RG280 / RG480 series).
* **Industrial Process:** Automated erecting, bottom-sealing, hygienic conditioning/sanitization, volumetric liquid filling (milk, dairy, juices, liquid food), top-sealing, and cap/spout application for paperboard cartons.
* **Dataset Architecture:** Provided at two complementary levels of granularity suitable for **Predictive Maintenance (PdM)**, **Alarm Forecasting**, and **Industrial AI Copilot** reasoning:
  1. **`raw_data.csv`** — Event-driven state-interval logs (429,394 rows × 10 columns).
  2. **`sequences_1h_data.csv`** — Fixed 1-hour aggregated feature windows (23,376 rows × 163 columns).

---

## 2. Machine Fleet & Coverage Timeline

Each `equipment_ID` represents a distinct production machine operating across multi-year horizons:

| Equipment ID | Observation Start (UTC) | Observation End (UTC) | Active 1-Hour Windows (`sequences_1h_data.csv`) |
| :--- | :--- | :--- | :--- |
| **`s_1`** | `2020-01-01 14:00:00` | `2021-12-31 13:00:00` | 8,973 hourly windows |
| **`s_2`** | `2020-06-17 08:00:00` | `2021-12-31 07:00:00` | 2,725 hourly windows |
| **`s_3`** | `2020-10-07 12:00:00` | `2022-01-01 23:00:00` | 2,976 hourly windows |
| **`s_4`** | `2020-01-01 01:00:00` | `2022-01-01 23:00:00` | 3,959 hourly windows |
| **`s_5`** | `2020-01-20 08:00:00` | `2022-01-01 12:00:00` | 4,743 hourly windows |

*(Note: `raw_data.csv` also includes pre-production warmup/scheduled downtime intervals prior to the first active production hour, such as `2020-01-01 11:21:28` for `s_1`.)*

---

## 3. File 1: `raw_data.csv` (Event-Level State Intervals)

### Granularity & Row Definition
* **Dimensions:** `429,394` rows × `10` columns (`49.3 MB`).
* **What Each Row Represents:** A single, continuous, uninterrupted operational state interval on a specific machine (`equipment_ID`). Rather than fixed-rate polling (e.g., 1 Hz), the PLC logs an event row whenever the machine transitions between operational states (`type`) or triggers/clears an alarm (`alarm`). Consecutive rows for the same machine are contiguous (`row[i].end == row[i+1].start`).

### Schema & Column Definitions

| Column Name | Data Type (Pandas / SQL) | Unit / Format | Description & Operational Meaning |
| :--- | :--- | :--- | :--- |
| **`interval_start`** | `string` / `TIMESTAMP (UTC)` | ISO-8601 (`YYYY-MM-DD HH:MM:SS.sss+00:00`) | Human-readable UTC timestamp marking the exact start of the state interval. |
| **`equipment_ID`** | `string` / `VARCHAR` | Categorical (`s_1` – `s_5`) | Unique identifier for the packaging machine. |
| **`alarm`** | `string` / `VARCHAR` | Categorical (`A_000` – `A_132`) | Active fault/stop code during the interval (133 distinct codes). `A_000` denotes no active alarm; `A_001`–`A_132` denote specific anonymized PLC fault interlocks. |
| **`type`** | `string` / `VARCHAR` | Categorical (5 states) | Machine operational state during the interval: `production`, `idle`, `downtime`, `performance_loss`, or `scheduled_downtime`. |
| **`start`** | `float64` / `DOUBLE` | Unix Epoch Seconds | Numeric start timestamp (seconds elapsed since `1970-01-01 00:00:00 UTC`, with millisecond decimal precision). |
| **`end`** | `float64` / `DOUBLE` | Unix Epoch Seconds | Numeric end timestamp (`end - start` equals duration in seconds). |
| **`elapsed`** | `int64` / `BIGINT` | Milliseconds (`ms`) | Exact duration of the interval (`(end - start) * 1000`). |
| **`pi`** | `int64` / `BIGINT` | Package Count | Cumulative odometer counter of **input packages** (carton blanks fed into the machine). |
| **`po`** | `int64` / `BIGINT` | Package Count | Cumulative odometer counter of **output packages** (finished cartons discharged to outfeed). Differences between `pi` and `po` reflect internal buffer holdings or rejected cartons. |
| **`speed`** | `int64` / `BIGINT` | Packages / Hour (`pph`) | Instantaneous operating throughput during the interval (`0` during stops/downtime; positive during `production` and `performance_loss`). |

### Operational State (`type`) Taxonomy
1. **`production`**: Normal automated filling and sealing at target line speed (`alarm = A_000`).
2. **`performance_loss`**: Machine is running (`speed > 0`) but below nominal rated throughput (e.g., ramp-up after a stop, starvation/accumulation throttling, or low-speed recovery).
3. **`downtime`**: Unplanned stoppage caused by equipment faults, jams, or interlock trips (typically paired with an active alarm `A_001`–`A_132`).
4. **`idle`**: Machine is powered and ready (`speed = 0`, `alarm = A_000`) but waiting on upstream product supply, downstream line clearance, or operator start.
5. **`scheduled_downtime`**: Planned non-operating periods such as Clean-in-Place (CIP) sterilization cycles, shift changeovers, format/recipe changes, or preventive maintenance.

---

## 4. File 2: `sequences_1h_data.csv` (Hourly Aggregated Windows)

### Granularity & Row Definition
* **Dimensions:** `23,376` rows × `163` columns (`11.7 MB`).
* **What Each Row Represents:** A fixed **1-hour aggregated feature vector** summarizing machine utilization, state-transition volatility, and alarm frequencies for a single `equipment_ID` within a 1-hour bucket (`[interval_start, interval_start + 1h)`). Designed directly for tabular machine learning, anomaly scoring, and time-series forecasting.

### Schema & Column Groups

| Column / Group | Count | Data Type | Range / Unit | Description & Calculation Logic |
| :--- | :--- | :--- | :--- | :--- |
| **`interval_start`** | 1 | `string` / `TIMESTAMP` | `YYYY-MM-DD HH:00:00` | Top-of-the-hour timestamp identifying the 1-hour aggregation window. |
| **`equipment_ID`** | 1 | `string` / `VARCHAR` | `s_1` – `s_5` | Identifier of the packaging machine. |
| **`%idle`** | 1 | `float64` / `DOUBLE` | `0.0` – `1.0` | Proportion of total interval duration in `idle` state. |
| **`%production`** | 1 | `float64` / `DOUBLE` | `0.0` – `1.0` | Proportion of total interval duration in `production` state. |
| **`%downtime`** | 1 | `float64` / `DOUBLE` | `0.0` – `1.0` | Proportion of total interval duration in unplanned `downtime`. |
| **`%performance_loss`** | 1 | `float64` / `DOUBLE` | `0.0` – `1.0` | Proportion of total interval duration in `performance_loss`. |
| **`%scheduled_downtime`** | 1 | `float64` / `DOUBLE` | `0.0` – `1.0` | Proportion of total interval duration in `scheduled_downtime`. |
| **`#changes`** | 1 | `float64` / `INT` | `>= 0` | Total number of operational state transitions within the hour (a key indicator of micro-stoppage instability). |
| **`<state1>/<state2>`** | 25 | `float64` / `INT` | `>= 0` | Transition matrix counts (5 × 5 combinations, e.g., `production/downtime`, `downtime/idle`, `idle/production`) tracking exact directional shifts between states. |
| **`count_sum`** | 1 | `int64` / `BIGINT` | `>= 0` | Total count of all recorded alarm events triggered during that hour. |
| **`A_001` – `A_132`** | 130 | `float64` / `INT` (Nullable) | `>= 0` or `NaN` | Individual frequency counters per alarm code within the hour. `NaN` indicates an alarm code not applicable to that machine's hardware configuration. |

---

## 5. Data Reconciliation & Engineering Notes (Raw vs. 1h Sequences)

When linking `raw_data.csv` and `sequences_1h_data.csv` inside an Industrial AI pipeline, three structural rules govern how the hourly table is constructed from raw intervals:

1. **Active Production Hour Filtering:** `raw_data.csv` spans `36,860` distinct machine-hours, whereas `sequences_1h_data.csv` retains `23,376` machine-hours (`63.4%`). Purely inactive hours (e.g., extended overnight `scheduled_downtime` or `idle` where `%production == 0`) are excluded from the hourly sequence dataset.
2. **Unclipped Interval Attribution:** Events starting inside hour $H$ and ending in hour $H+1$ have their full `elapsed` duration attributed to hour $H$ (grouped by `floor(interval_start, '1h')`) rather than split across the hour boundary, and state percentages (`%production`, etc.) are normalized by the sum of `elapsed` durations of events starting in that hour.
3. **Alarm Code Anonymization & Functional Signatures:** OEM PLC alarm text descriptions were intentionally anonymized into `A_000`–`A_132` by the dataset authors to protect proprietary equipment IP. However, behavioral profiling across `raw_data.csv` reveals clear operational groupings:
   * **Universal High-Frequency Micro-Stops (`A_005`, `A_010`):** 15–20s median stops across all machines (`s_1`–`s_5`) that auto-resume into `production`—characteristic of downstream outfeed conveyor accumulation (`po` backpressure).
   * **Universal Extended Stops (`A_001`, `A_006`):** 84–180s+ median stops that frequently recover via `performance_loss`—characteristic of thermal/ultrasonic sealing or sterilization temperature interlocks.
   * **Infeed Blank Misfeeds (`A_002`):** Increments `pi` while `po` remains static, followed 95% of the time by `performance_loss` ramp-up.
   * **Machine-Specific Optional Modules (`A_065`–`A_068` on `s_1`; `A_101` on `s_2`/`s_3`/`s_5`):** Account for the largest cumulative downtime hours on their respective machines—characteristic of optional screw-cap/spout applicators or aseptic dosing attachments.

---

## 6. Relevance to Showcase 02: Predictive Maintenance & Industrial AI Copilot

* **Multi-Horizon Analytics:** `sequences_1h_data.csv` provides clean, engineered state-transition and alarm-rate features (`#changes`, `production/downtime`, rolling `count_sum`) ideal for predicting impending `downtime` spikes or throughput degradation (`%performance_loss`) in the next 1–4 hours.
* **Root-Cause & Event Drill-Down for the AI Copilot:** When an anomaly or high-downtime hour is flagged in `sequences_1h_data.csv`, the AI Copilot can query `raw_data.csv` for that exact `(equipment_ID, interval_start)` window to retrieve the exact sequence of alarm codes, stop durations (`elapsed`), and `pi`/`po` throughput losses to generate human-readable maintenance diagnostics.
