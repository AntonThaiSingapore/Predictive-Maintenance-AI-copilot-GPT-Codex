"""Render the measured quality and exploration reports."""

from datetime import datetime

from .qa import PRELIMINARY


def cell(value) -> str:
    if value is None:
        return "—"
    if isinstance(value, int):
        return f"{value:,}"
    if isinstance(value, float):
        return f"{value:,.6g}"
    if isinstance(value, datetime):
        return value.isoformat(sep=" ")
    return str(value).replace("|", "\\|")


def table(header, body) -> str:
    def line(values):
        return "| " + " | ".join(cell(value) for value in values) + " |"

    return "\n".join([line(header), line(["---"] * len(header)), *(line(row) for row in body)])


def summed(detail, key: str, value: str) -> tuple[int, int]:
    group = [row for row in detail if row[key] == value]
    return sum(row["evaluable"] for row in group), sum(row["positives"] for row in group)


def rate(numerator: int, denominator: int) -> str:
    return f"{numerator / denominator:.2%}" if denominator else "—"


def write_qa(folder, sources, raw, published, validation, cohorts, comparison):
    detail = cohorts["machine_split"]
    counts = {status: sum(row["machine_hours"] for row in cohorts["hours"] if row["quality"] == status)
              for status in ("qualified", "partial", "overlap", "unobserved")}
    role_counts = []
    for role in ("train", "calibration", "threshold", "test"):
        group = [row for row in detail if row["evaluation_role"] == role]
        eligible = sum(row["past_eligible"] for row in group)
        unknown = sum(row["eligible_unknown"] for row in group)
        evaluable, positives = summed(detail, "evaluation_role", role)
        retained = [sum(row[field] for row in group) for field in (
            "completed_only_eligible", "completed_only_evaluable", "completed_only_positives",
        )]
        role_counts.append((role, eligible, unknown, evaluable, positives, rate(positives, evaluable), *retained))
    parts = [
        "# Gate A data quality and reconciliation",
        "All timestamps in this report use UTC. Counts come from a full build on the audited inputs.",
        "## Source identity",
        table(("Input", "Bytes", "Data rows", "Columns", "SHA-256"), (
            (name, fact["bytes"], fact.get("rows"), fact.get("columns"), f"`{fact['sha256']}`") for name, fact in sources.items()
        )),
        "## Raw interval checks",
        table(("Check", "Result"), ((key.replace("_", " "), value) for key, value in raw.items())),
        "The precision check uses exact decimal endpoints. Parsing numeric endpoints with the default pandas float reader "
        f"reproduces the preliminary {raw['pandas_float_elapsed_gt_1ms']:,} differences above 1 ms. The 2 ms tolerance "
        "passes under both representations. Any structural source error halts the build before hourly reconstruction.",
        "## Published hourly reconciliation",
        table(("Check", "Result"), ((name.replace("_", " "), ", ".join(value) if isinstance(value, list) else value)
                                    for name, value in published.items())),
        "The reconstruction sums `elapsed` by event start hour for this comparison only. Every published state fraction "
        "matches that method to 1e-6. A crossing interval can carry minutes from later hours into its start-hour bucket. "
        "The file also selects hours with recorded downtime and leaves many consecutive clock hours out. The precise "
        "selection algorithm and the meaning of machine-specific alarm nulls remain unresolved.",
        "## Wall-clock coverage and attrition",
        table(("Hour quality", "Machine-hours"), counts.items()),
        f"{sum(counts.values()):,} clock hours span the five machine-specific ranges. "
        f"{sum(counts.values()) - counts['unobserved']:,} intersect at least one event. Coverage is the union of clipped intervals. "
        "In buckets with conflicting intervals, state durations remain unknown. Eligibility requires at least 3,599 "
        "covered seconds and 600 seconds of operation in the preceding clock hour.",
        table(("Past-only eligibility status", "Origins"), ((r["eligibility_status"], r["origins"]) for r in cohorts["eligibility"])),
        table(("Target quality among past-eligible origins with unknown labels", "Origins"),
              ((r["target_quality"], r["origins"]) for r in cohorts["unknown_eligible"])),
        "## Comparison with the preliminary audit",
        f"The wider mask on all hours touched by the full span of a later overlapping interval marks {comparison['wider_mask_hours']} hours. "
        "This reproduces the preliminary split counts. The feature contract quarantines the portion where the records actually overlap. "
        "That rule preserves later hours where only one interval remains. The following rows show the restored hours and labeled origins.",
        table(("Machine", "Restored clock hour", "Coverage seconds", "Quality"),
              (r.values() for r in comparison["restored_hours"])),
        table(("Machine", "Restored origin", "Split", "Next-hour downtime seconds", "Label"),
              (r.values() for r in comparison["restored_origins"])),
    ]
    for key in ("machine", "split"):
        group_key = "equipment_ID" if key == "machine" else "split"
        body = []
        for value, (old_n, old_pos) in PRELIMINARY[key].items():
            n, pos = summed(detail, group_key, value)
            body.append((value, old_n, n, f"{n - old_n:+,}", pos, f"{pos - old_pos:+,}", rate(pos, n)))
        parts.append(table((key.capitalize(), "Audit evaluable", "Gate A evaluable", "Δ evaluable", "Gate A positive",
                            "Δ positive", "Gate A rate"), body))
    parts.extend([
        table(("Minutes required", "Gate A positive", "Audit positive", "Gate A rate"), (
            (r["minutes"], r["positives"], PRELIMINARY["threshold"][r["minutes"]], rate(r["positives"], r["evaluable"]))
            for r in cohorts["threshold_sensitivity"]
        )),
        "The threshold comparison describes historical feasibility. The primary label stays fixed at ten minutes.",
        "## Validation periods and record availability",
        table(("Period", "Past-eligible", "Unknown future label", "Evaluable", "Positive", "Positive rate", "Completed-only eligible",
               "Completed-only evaluable", "Completed-only positive"), role_counts),
        "The availability sensitivity repeats the preceding-hour coverage and operating checks within the primary cohort "
        "using only intervals closed by the origin. Target evaluation stays the same. The sample-size loss measures reliance "
        "on observing a current state before its interval closes. Source recording latency remains unknown.",
        "[Machine and period counts](split_counts.csv) include eligible origins with unknown labels and evaluable origins "
        "with downtime immediately before T.",
        "## Build-time checks",
        table(("Check", "Violations", "Status"), ((key.replace("_", " "), count, "Pass") for key, count in validation.items())),
    ])
    (folder / "QA.md").write_text("\n\n".join(parts) + "\n", encoding="utf-8")


def write_eda(folder, eda, largest_clock_differences):
    fleet = eda["fleet_coverage"]
    pareto = eda["alarm_pareto"]
    leading = pareto.groupby("alarm")[["activation_starts", "active_minutes"]].sum()
    leading_starts = leading.activation_starts.idxmax()
    leading_duration = leading.active_minutes.idxmax()
    features = eda["feature_profile"]
    drift_names = ("downtime_seconds_1h", "alarm_starts_1h", "downtime_seconds_2h", "qualified_hours_24h")
    drift = features.loc[features.feature.isin(drift_names)]
    parts = [
        "# Gate A exploratory data analysis",
        "These charts describe recorded PIADE operations. Machine availability is derived from logged time and recorded states. "
        "Absolute plant availability, maintenance recovery times and true equipment failure rates require additional evidence.",
        "## Coverage and observed state mix",
        "![Daily coverage and quality by machine](coverage.png)",
        "The top panel uses the union of clipped intervals over the clock time in each machine's daily span. The lower panel "
        "uses the share of clock hours passing coverage and overlap checks. Pale cells inside a span can represent gaps. "
        "Grey covers days outside the span. Overlap hours contribute to union coverage and are excluded from state summaries.",
        table(("Machine", "Raw rows", "Published hours", "Span hours", "Unobserved hours", "Qualified hours", "Usable observed hours",
               "Downtime share of usable time", "Transitions per observed hour"), (
            (r.equipment_ID, r.raw_rows, r.published_rows, r.span_hours, r.unobserved_hours, r.qualified_hours,
             f"{r.usable_hours:,.1f}", rate(r.downtime_hours, r.usable_hours), f"{r.observed_transitions / r.usable_hours:.2f}")
            for r in fleet.itertuples()
        )),
        "![State mix and downtime distributions](operations.png)",
        "[Fleet coverage and UTC ranges](fleet_coverage.csv) · [Raw state counts and speed distribution](raw_state_speed.csv) · "
        "[Machine-specific transition rates](transition_rates.csv)",
        "## Alarm and stop evidence",
        f"{leading_starts} has the most observed activation starts ({int(leading.loc[leading_starts, 'activation_starts']):,}). "
        f"{leading_duration} accounts for the most observed active-alarm time ({leading.loc[leading_duration, 'active_minutes']:,.1f} minutes). "
        "An activation requires a contiguous prior row and a code change into an active code. The first active row after a gap "
        "contributes to observed duration and has a left-censored start. Codes identify patterns only. OEM meanings are unavailable.",
        "![Alarm Pareto charts](alarms.png)",
        table(("Machine", "Complete stop episodes", "Censored candidates", "Candidates touching overlap", "Median seconds", "P90 seconds",
               "Qualified hours with at least two observed entries"), (
            (r.equipment_ID, r.complete_episodes, r.censored_episodes, r.overlap_episodes, f"{r.median_seconds:.2f}",
             f"{r.p90_seconds:.2f}", int(fleet.loc[fleet.equipment_ID == r.equipment_ID, "qualified_hours_with_repeated_entries"].iloc[0]))
            for r in eda["downtime_episodes"].itertuples()
        )),
        "Complete episodes have an observed contiguous entry and exit and touch no overlap hour. A stop can contain multiple "
        "alarm codes or raw interval rows. The table reports episode length and recurrence over observed history.",
        "[Alarm frequencies and minutes by machine and code](alarm_pareto.csv) · [Downtime episode distributions](downtime_episodes.csv)",
        "## Time trends, missingness and drift",
        "![Monthly downtime and next-hour target trends](temporal.png)",
        "Monthly downtime uses usable observed seconds. Target prevalence uses eligible origins with a qualified following hour. "
        "The counts in the monthly table show when rates have little support. Calendar time is UTC, with no inferred shift schedule.",
        table(("Split", "Past-only feature", "Past-eligible origins", "Missing", "P10", "Median", "P90"), (
            (r.split, f"`{r.feature}`", r.origins, r.missing, r.p10, r.median, r.p90) for r in drift.itertuples()
        )),
        "The feature profile uses past eligibility alone. Partitions summarize changes in regime and coverage. "
        "Label-based test performance and feature selection are reserved for model validation.",
        "![Training-only numerical feature correlations](correlations.png)",
        "Pairwise Spearman correlations use at least 100 past-eligible training origins. Shared duration denominators "
        "and overlapping windows can create strong associations between measurements.",
        "[Monthly data and denominators](monthly_trends.csv) · [Feature missingness and quantiles](feature_profile.csv) · "
        "[Training correlations](train_feature_correlations.csv) · [Published alarm nulls by machine and code](published_alarm_missingness.csv)",
        "## Start-hour attribution example",
        "Largest downtime-share differences among coverage-qualified hours with published rows. Each published fraction "
        "is reproduced from the total `elapsed` of raw intervals starting in that bucket. The wall-clock fraction uses "
        "only downtime observed within the hour divided by covered seconds.",
        table(("Machine", "Hour (UTC)", "Start-attributed seconds", "Covered seconds", "Published downtime share", "Wall-clock downtime share"),
              (r.values() for r in largest_clock_differences)),
        "See [QA and reconciliation](QA.md) for fleet-wide differences and the documented comparison with the preliminary cohort.",
    ]
    (folder / "EDA.md").write_text("\n\n".join(parts) + "\n", encoding="utf-8")
