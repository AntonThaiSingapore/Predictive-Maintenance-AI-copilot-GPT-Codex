"""Descriptive EDA for the actual historical dataset."""

import matplotlib
import numpy as np
import pandas as pd

from .contract import MACHINES, POLICY_START, STATES, TEST_START, VALIDATION_START

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt

PALETTE = ("#607384", "#087f72", "#a43e3e", "#a2671a", "#4f619a")
CORRELATION_FIELDS = (
    "downtime_seconds_1h", "production_seconds_1h", "performance_loss_seconds_1h",
    "alarm_starts_1h", "active_alarm_seconds_1h", "downtime_entries_1h", "max_stop_seconds_1h",
    "transitions_per_observed_hour_1h", "mean_downtime_seconds_6h", "qualified_hours_24h",
)


def save_plot(fig, folder, name):
    fig.savefig(folder / name, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def plot_coverage(db, folder):
    daily = db.sql("""
        SELECT equipment_ID, date_trunc('day', clock_hour_start) AS day,
            100 * sum(coverage_ticks) / (count(*) * hour_ticks()) AS observed_pct,
            100.0 * countif(coverage_qualified) / count(*) AS qualified_pct
        FROM hourly_observed GROUP BY 1, 2 ORDER BY 1, 2
    """).df()
    days = pd.date_range(daily.day.min(), daily.day.max(), freq="D")
    extent = (mdates.date2num(days[0]), mdates.date2num(days[-1] + pd.Timedelta(days=1)), 4.5, -0.5)
    cmap = plt.get_cmap("YlGnBu").with_extremes(bad="#dce1e7")
    fig, axes = plt.subplots(2, 1, figsize=(12, 4.7), layout="constrained", sharex=True)
    for ax, title, column in zip(axes, ("Time covered by recorded intervals", "Hours passing coverage and overlap checks"),
                                 ("observed_pct", "qualified_pct")):
        matrix = daily.pivot(index="equipment_ID", columns="day", values=column).reindex(index=MACHINES, columns=days)
        chart = ax.imshow(matrix, cmap=cmap, vmin=0, vmax=100, aspect="auto", extent=extent, interpolation="nearest")
        ax.set_yticks(range(len(MACHINES)), MACHINES)
        ax.set_title(title, loc="left")
    axes[-1].xaxis.set_major_locator(mdates.MonthLocator(interval=3))
    axes[-1].xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    axes[-1].set_xlabel("Date (UTC) · grey marks dates outside each machine's recorded span")
    fig.colorbar(chart, ax=axes, ticks=[0, 25, 50, 75, 100], label="Percent of time or hours within each day")
    save_plot(fig, folder, "coverage.png")


def plot_operations(db, fleet, folder):
    distribution = db.sql("""
        SELECT equipment_ID, downtime_seconds / 60 AS downtime_minutes
        FROM hourly_observed WHERE coverage_qualified ORDER BY equipment_ID, clock_hour_start
    """).df()
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.7), layout="constrained")
    left = np.zeros(len(fleet))
    for state, color in zip(STATES, PALETTE):
        share = 100 * fleet[f"{state}_hours"] / fleet["usable_hours"]
        axes[0].barh(fleet.equipment_ID, share, left=left, color=color, label=state.replace("_", " "))
        left += share.to_numpy()
    axes[0].legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncols=3, frameon=False, fontsize=8)
    axes[0].set_xlim(0, 100)
    axes[0].invert_yaxis()
    axes[0].set_xlabel("Percent of usable observed time")
    axes[0].set_title("State mix by machine", loc="left")
    axes[1].boxplot([distribution.loc[distribution.equipment_ID == m, "downtime_minutes"] for m in MACHINES],
                    tick_labels=MACHINES, orientation="horizontal", showfliers=False, whis=(5, 95),
                    medianprops={"color": "#a43e3e", "linewidth": 2})
    axes[1].invert_yaxis()
    axes[1].set_xlim(-1, 61)
    axes[1].grid(axis="x", alpha=0.25)
    axes[1].set_xlabel("Downtime minutes per qualified hour (5th–95th percentile whiskers)")
    axes[1].set_title("Hourly downtime distribution", loc="left")
    save_plot(fig, folder, "operations.png")


def plot_alarms(pareto, folder):
    overall = pareto.groupby("alarm", as_index=False)[["activation_starts", "active_minutes"]].sum()
    fig, axes = plt.subplots(2, 1, figsize=(10, 6.4), layout="constrained")
    for ax, metric, title, unit, color in (
        (axes[0], "activation_starts", "Alarm activations", "Observed starts", "#087f72"),
        (axes[1], "active_minutes", "Alarm exposure", "Observed active minutes", "#4f619a"),
    ):
        top = overall.sort_values([metric, "alarm"], ascending=[False, True]).head(12)
        ax.bar(top.alarm, top[metric], color=color, alpha=0.84)
        ax.set_title(title, loc="left")
        ax.set_ylabel(unit)
        ax.grid(axis="y", alpha=0.2)
        ax.ticklabel_format(style="plain", axis="y")
        cumulative = ax.twinx()
        cumulative.plot(top.alarm, 100 * top[metric].cumsum() / overall[metric].sum(), marker="o", color="#a2671a")
        cumulative.set_ylim(0, 105)
        cumulative.set_ylabel("Cumulative % of all codes")
    save_plot(fig, folder, "alarms.png")


def plot_temporal(monthly, folder):
    fig, axes = plt.subplots(2, 1, figsize=(11.5, 6.0), layout="constrained", sharex=True)
    for machine, color in zip(MACHINES, PALETTE):
        history = monthly.loc[monthly.equipment_ID == machine]
        axes[0].plot(history.month, 100 * history.downtime_share_known, marker=".", color=color, label=machine)
        axes[1].plot(history.month, 100 * history.positive_rate, marker=".", color=color)
    axes[0].set_title("Observed downtime share", loc="left")
    axes[0].set_ylabel("% of usable observed time")
    axes[1].set_title("Next-hour target prevalence", loc="left")
    axes[1].set_ylabel("% of evaluable origins")
    axes[0].legend(loc="upper right", ncols=5, frameon=False)
    for ax in axes:
        for date in (VALIDATION_START, POLICY_START, TEST_START):
            ax.axvline(pd.Timestamp(date), color="#64748b", linewidth=0.9, linestyle="--")
        ax.grid(axis="y", alpha=0.22)
    axes[1].xaxis.set_major_locator(mdates.MonthLocator(interval=2))
    axes[1].xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    axes[1].set_xlabel("Month (UTC) · dashed lines mark calibration, threshold selection and test start")
    save_plot(fig, folder, "temporal.png")


def plot_correlations(correlation, folder):
    labels = ("Downtime", "Production", "Performance loss", "Alarm starts", "Active alarm time", "Downtime entries",
              "Longest stop", "Transition rate", "Mean downtime (6 h)", "Qualified hours (24 h)")
    fig, ax = plt.subplots(figsize=(8.0, 6.8), layout="constrained")
    chart = ax.imshow(correlation, vmin=-1, vmax=1, cmap="RdBu_r")
    ax.set_xticks(range(len(labels)), labels, rotation=45, ha="right", rotation_mode="anchor")
    ax.set_yticks(range(len(labels)), labels)
    for row, values in enumerate(correlation.to_numpy()):
        for col, value in enumerate(values):
            ax.text(col, row, f"{value:.2f}" if np.isfinite(value) else "–", ha="center", va="center",
                    fontsize=8, color="white" if abs(value) > 0.65 else "#172638")
    ax.set_title("Spearman correlations in past-eligible training origins", loc="left")
    fig.colorbar(chart, ax=ax, label="Spearman ρ")
    save_plot(fig, folder, "correlations.png")


def explore(db, folder) -> dict[str, pd.DataFrame]:
    """Write aggregate tables and publication-size plots with explicit denominators."""
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.titleweight": "bold", "text.color": "#172638"})
    fleet = db.sql("""
        WITH raw AS (
            SELECT equipment_ID, count(*) AS raw_rows, min(start_utc) AS raw_first_utc, max(end_utc) AS raw_last_end_utc
            FROM raw_intervals GROUP BY 1
        ), published AS (
            SELECT equipment_ID, count(*) AS published_rows, min(interval_start) AS published_first_utc,
                max(interval_start) AS published_last_utc
            FROM published_hours GROUP BY 1
        ), clock AS (
            SELECT equipment_ID, count(*) AS span_hours, countif(quality = 'unobserved') AS unobserved_hours,
                countif(coverage_qualified) AS qualified_hours, sum(coverage_ticks) / hour_ticks() AS observed_hours,
                sum(coverage_ticks) FILTER (WHERE NOT has_overlap) / hour_ticks() AS usable_hours,
                sum(production_seconds) / 3600 AS production_hours,
                sum(performance_loss_seconds) / 3600 AS performance_loss_hours,
                sum(idle_seconds) / 3600 AS idle_hours, sum(downtime_ticks) / hour_ticks() AS downtime_hours,
                sum(scheduled_downtime_seconds) / 3600 AS scheduled_downtime_hours,
                sum(state_transitions) AS observed_transitions,
                sum(alarm_starts) AS alarm_starts, sum(left_censored_alarms) AS left_censored_alarm_entries,
                countif(coverage_qualified AND downtime_entries >= 2) AS qualified_hours_with_repeated_entries
            FROM hourly_observed GROUP BY 1
        )
        SELECT * FROM raw JOIN published USING (equipment_ID) JOIN clock USING (equipment_ID) ORDER BY equipment_ID
    """).df()
    transitions = db.sql("""
        WITH exposure AS (
            SELECT equipment_ID, sum(coverage_ticks) / hour_ticks() AS known_hours
            FROM hourly_observed WHERE NOT has_overlap GROUP BY 1
        )
        SELECT t.equipment_ID, from_state, to_state, sum(transitions)::BIGINT AS observed_transitions,
            observed_transitions / known_hours AS transitions_per_observed_hour
        FROM hourly_transition_summary AS t JOIN exposure USING (equipment_ID)
        GROUP BY t.equipment_ID, from_state, to_state, known_hours ORDER BY 1, observed_transitions DESC, 2, 3
    """).df()
    pareto = db.sql("""
        SELECT equipment_ID, alarm, sum(activation_starts)::BIGINT AS activation_starts,
            sum(left_censored_starts)::BIGINT AS left_censored_starts,
            sum(intersecting_interval_rows)::BIGINT AS intersecting_interval_rows,
            in_seconds(sum(active_ticks)) / 60 AS active_minutes,
            in_seconds(sum(downtime_ticks)) / 60 AS downtime_minutes
        FROM hourly_alarm_summary GROUP BY 1, 2 ORDER BY 1, activation_starts DESC, 2
    """).df()
    episodes = db.sql("""
        WITH exits AS (
            SELECT interval_id, lead(type) OVER machine_time AS following_state,
                lead(contiguous_previous) OVER machine_time AS contiguous_exit
            FROM raw_intervals WINDOW machine_time AS (PARTITION BY equipment_ID ORDER BY start_tick)
        ), episode AS (
            SELECT s.equipment_ID, s.downtime_episode_tick, in_seconds(sum(duration_ticks)) AS observed_seconds,
                bool_or(downtime_entry_here) AS known_entry,
                bool_or(contiguous_exit AND following_state <> 'downtime') AS known_exit,
                bool_or(h.has_overlap) AS conflicted
            FROM hour_segments AS s JOIN exits USING (interval_id)
            JOIN hourly_observed AS h USING (equipment_ID, hour_start_tick)
            WHERE s.type = 'downtime' GROUP BY 1, 2
        )
        SELECT equipment_ID, count(*) AS episode_candidates,
            countif(conflicted) AS overlap_episodes,
            countif(NOT known_entry OR NOT coalesce(known_exit, false)) AS censored_episodes,
            countif(known_entry AND known_exit AND NOT conflicted) AS complete_episodes,
            median(observed_seconds) FILTER (WHERE known_entry AND known_exit AND NOT conflicted) AS median_seconds,
            quantile_cont(observed_seconds, 0.9) FILTER (WHERE known_entry AND known_exit AND NOT conflicted) AS p90_seconds
        FROM episode GROUP BY 1 ORDER BY 1
    """).df()
    monthly = db.sql("""
        WITH coverage AS (
            SELECT equipment_ID, date_trunc('month', clock_hour_start) AS month,
                count(*) AS span_hours, countif(coverage_qualified) AS qualified_hours,
                sum(downtime_ticks) / nullif(sum(coverage_ticks) FILTER (WHERE NOT has_overlap), 0) AS downtime_share_known
            FROM hourly_observed GROUP BY 1, 2
        ), labels AS (
            SELECT equipment_ID, date_trunc('month', prediction_origin) AS month,
                countif(evaluable) AS evaluable, avg(label) FILTER (WHERE evaluable) AS positive_rate
            FROM labeled_origins GROUP BY 1, 2
        )
        SELECT * FROM coverage FULL JOIN labels USING (equipment_ID, month) ORDER BY 1, 2
    """).df()
    state_profile = db.sql("""
        SELECT type AS state, count(*) AS raw_rows, median(speed) AS median_speed,
            quantile_cont(speed, 0.95) AS p95_speed, countif(speed = 0) AS zero_speed_rows
        FROM raw_intervals GROUP BY 1 ORDER BY raw_rows DESC
    """).df()
    features = db.sql("""
        SELECT l.split, p.* EXCLUDE (equipment_ID, origin_tick, prediction_origin, eligible_at_origin,
            eligibility_status, max_feature_evidence_at)
        FROM prediction_origins AS p JOIN labeled_origins AS l USING (equipment_ID, prediction_origin)
        WHERE p.eligible_at_origin AND l.split IS NOT NULL ORDER BY p.equipment_ID, p.prediction_origin
    """).df()
    feature_profile = []
    for split, group in features.groupby("split", sort=True):
        for name, values in group.drop(columns="split").items():
            quantiles = values.quantile([0.1, 0.5, 0.9]).tolist() if pd.api.types.is_numeric_dtype(values) else [None] * 3
            feature_profile.append((split, name, len(values), int(values.isna().sum()), *quantiles))
    correlation = features.loc[features.split == "train", list(CORRELATION_FIELDS)].corr(method="spearman", min_periods=100)
    outputs = {
        "fleet_coverage": fleet,
        "alarm_pareto": pareto,
        "transition_rates": transitions,
        "downtime_episodes": episodes,
        "monthly_trends": monthly,
        "raw_state_speed": state_profile,
        "published_alarm_missingness": db.sql("SELECT * FROM published_missingness ORDER BY 1, 2").df(),
        "feature_profile": pd.DataFrame(feature_profile, columns=["split", "feature", "origins", "missing", "p10", "median", "p90"]),
        "train_feature_correlations": correlation.reset_index(names="feature"),
    }
    for name, frame in outputs.items():
        frame.to_csv(folder / f"{name}.csv", index=False, float_format="%.10g")
    plot_coverage(db, folder)
    plot_operations(db, fleet, folder)
    plot_alarms(pareto, folder)
    plot_temporal(monthly, folder)
    plot_correlations(correlation, folder)
    return outputs
