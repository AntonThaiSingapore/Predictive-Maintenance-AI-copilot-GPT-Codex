"""Render Gate B plots and reviewer-facing reports from evaluated results."""

import numpy as np
import pandas as pd

from analytics.eda import plt, save_plot
from analytics.reporting import table

from .protocol import FALSE_ALERT_BUDGET, MODEL_NAMES

COLORS = {"prevalence": "#64748b", "persistence": "#9a610a", "logistic": "#147970", "xgboost": "#34589e"}


def configure_plots():
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False,
                        "axes.spines.right": False, "axes.titleweight": "bold", "text.color": "#172638"})


def fmt(value, digits=3):
    return "—" if pd.isna(value) else f"{value:.{digits}f}"


def percentage(value):
    return "—" if pd.isna(value) else f"{value:.1%}"


def plot_ranking(tables, result, folder):
    curves = pd.DataFrame(tables["pr_roc_curves"])
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), layout="constrained")
    for name, color in COLORS.items():
        summary = result["test"][name]
        pr = curves.loc[curves.model.eq(name) & curves.curve.eq("pr")]
        roc = curves.loc[curves.model.eq(name) & curves.curve.eq("roc")]
        pr_label = f"{MODEL_NAMES[name]} · {fmt(summary['average_precision'])}"
        if name == "prevalence":
            axes[0].axhline(summary["prevalence"], color=color, linestyle="--", label=pr_label)
        else:
            axes[0].step(pr.x, pr.y, where="post", color=color, label=pr_label)
        axes[1].plot(roc.x, roc.y, color=color, label=f"{MODEL_NAMES[name]} · {fmt(summary['roc_auc'])}")
    axes[0].set(title="Precision and recall", xlabel="Recall", ylabel="Precision")
    axes[1].set(title="Receiver operating characteristic", xlabel="False-positive rate", ylabel="True-positive rate")
    for ax in axes:
        ax.set(xlim=(0, 1), ylim=(0, 1.02))
        ax.grid(alpha=0.22)
        ax.legend(frameon=False, fontsize=8)
    save_plot(fig, folder, "ranking.png")


def plot_calibration(tables, folder):
    bins = pd.DataFrame(tables["calibration_bins"])
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.8), sharey=True, layout="constrained")
    for ax, scale in zip(axes, ("uncalibrated", "calibrated")):
        ax.plot([0, 1], [0, 1], "--", color="#9ca3af", linewidth=1)
        points = bins.loc[bins.scale.eq(scale)]
        for name, group in points.groupby("model", sort=False):
            ax.plot(group.mean_score, group.observed_rate, marker="o", markersize=4, color=COLORS[name], label=MODEL_NAMES[name])
        ax.set(title=f"{scale.capitalize()} scores", xlabel="Mean score in populated bin", xlim=(0, 1), ylim=(0, 1))
        ax.grid(alpha=0.2)
    axes[0].set_ylabel("Observed positive rate")
    axes[1].legend(loc="upper left", frameon=False, fontsize=8)
    save_plot(fig, folder, "calibration.png")


def plot_policy(lock, result, folder, frozen):
    rows = pd.read_csv(frozen / "threshold_tradeoff.csv")
    fig, ax = plt.subplots(figsize=(8, 4.6), layout="constrained")
    for name, group in rows.groupby("model", sort=False):
        if name == "prevalence":
            ax.scatter(group.false_alerts_per_100, 100 * group.recall, color=COLORS[name], label=MODEL_NAMES[name], s=30)
        else:
            ax.step(group.false_alerts_per_100, 100 * group.recall, where="post", color=COLORS[name], label=MODEL_NAMES[name])
    selected = lock["selected"]
    chosen = rows.loc[rows.model.eq(selected) & rows.selected]
    ax.scatter(chosen.false_alerts_per_100, 100 * chosen.recall, color=COLORS[selected], marker="D", s=36, zorder=4,
               label="Frozen policy on validation")
    heldout = result["test"][selected]
    ax.scatter(heldout["false_alerts_per_100"], 100 * heldout["recall"], color="#171923", marker="X", s=55, zorder=4,
               label="Same policy on test")
    ax.axvline(FALSE_ALERT_BUDGET, color="#64748b", linestyle="--", label="False-alert budget")
    ax.set(title="Alert trade-off on July–August validation", xlabel="False alerts per 100 evaluable hours", ylabel="Recall (%)",
           xlim=(0, None), ylim=(0, 104))
    ax.legend(loc="lower right", frameon=False, fontsize=8)
    ax.grid(alpha=0.2)
    save_plot(fig, folder, "threshold_policy.png")


def plot_confusion(result, folder):
    fig, axes = plt.subplots(2, 2, figsize=(8, 6.7), layout="constrained")
    for ax, (name, measured) in zip(axes.flat, result["test"].items()):
        matrix = np.array([[measured["tn"], measured["fp"]], [measured["fn"], measured["tp"]]])
        ax.imshow(matrix, cmap="Blues", vmin=0, vmax=matrix.max())
        for row in range(2):
            for column in range(2):
                value = matrix[row, column]
                ax.text(column, row, f"{value:,}", ha="center", va="center", color="white" if value > matrix.max() * 0.55 else "#172638")
        ax.set_xticks([0, 1], ["No alert", "Alert"])
        ax.set_yticks([0, 1], ["Below burden", "Burden ≥10 min"])
        ax.set_title(MODEL_NAMES[name], loc="left")
    save_plot(fig, folder, "confusion.png")


def plot_strata(tables, selected, folder):
    groups = tables["test_slices"]
    monthly = groups.loc[groups.scope.eq("month") & groups.model.eq(selected)]
    machines = groups.loc[groups.scope.eq("machine")]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6), layout="constrained")
    for name, series in machines.groupby("model", sort=False):
        axes[0].plot(series.group, series.average_precision, "o-", color=COLORS[name], label=MODEL_NAMES[name])
    axes[0].set(title="Average precision by machine", ylabel="Average precision", ylim=(0, 1))
    axes[0].legend(frameon=False, fontsize=8)
    axes[1].plot(monthly.group, monthly.false_alerts_per_100, "o-", color=COLORS[selected])
    axes[1].axhline(FALSE_ALERT_BUDGET, color="#64748b", linestyle="--")
    axes[1].set(title="Frozen policy by test month", ylabel="False alerts per 100 evaluable hours", xlabel="UTC month", ylim=(0, None))
    axes[1].tick_params(axis="x", labelrotation=25)
    for ax in axes:
        ax.grid(axis="y", alpha=0.22)
    save_plot(fig, folder, "test_strata.png")


def plot_importance(tables, folder):
    summary = tables["grouped_permutation"].groupby("group").ap_drop.agg(["mean", "std"]).sort_values("mean")
    fig, ax = plt.subplots(figsize=(8.2, 4.4), layout="constrained")
    ax.barh(summary.index, summary["mean"], xerr=summary["std"], color="#297c83", capsize=3)
    ax.axvline(0, color="#52616b", linewidth=0.9)
    ax.set(title="Grouped permutation importance on test", xlabel="Change in average precision after shuffling (± repeat SD)")
    ax.grid(axis="x", alpha=0.22)
    save_plot(fig, folder, "importance.png")


def plot_anomaly(lock, tables, folder):
    data = pd.DataFrame(tables["anomaly_summary"])
    fig, axes = plt.subplots(1, 2, figsize=(9.5, 4), layout="constrained")
    for ax, category in zip(axes, ("machine", "month")):
        subset = data.loc[data.scope.eq(category)]
        ax.bar(subset.group, 100 * subset.flag_rate, color="#785697")
        ax.axhline(100 * lock["anomaly"]["validation_flag_rate"], linestyle="--", color="#64748b", label="Validation flag rate")
        ax.set(title=f"Unusualness flags by {category}", ylabel="% of past-eligible test origins", ylim=(0, None))
        ax.grid(axis="y", alpha=0.2)
        ax.legend(frameon=False, fontsize=8)
    axes[1].tick_params(axis="x", labelrotation=25)
    save_plot(fig, folder, "anomaly.png")


def model_line(name, summary):
    return (MODEL_NAMES[name], fmt(summary["average_precision"]), fmt(summary["roc_auc"]), fmt(summary["brier"], 4),
            fmt(summary["log_loss"], 4), percentage(summary["precision"]), percentage(summary["recall"]),
            fmt(summary["f1"]), fmt(summary["false_alerts_per_100"], 2), percentage(summary["alert_rate"]))


def interval(tables, scope, model, key):
    row = next((r for r in tables["intervals_95"] if (r["scope"], r["model"], r["metric"]) == (scope, model, key)), None)
    return f"{fmt(row['lower_95'])} to {fmt(row['upper_95'])}" if row else "—"


def render_reports(lock, result, tables, folder, frozen):
    configure_plots()
    selected = result["selected"]
    summary = result["test"][selected]
    frozen_model = lock["models"][selected]
    heldout_machine = tables["test_slices"].loc[lambda x: x.scope.eq("machine") & x.model.eq(selected)]
    ongoing = tables["test_slices"].loc[lambda x: x.scope.eq("state") & x.model.eq(selected)]
    choices = pd.read_csv(frozen / "candidate_selection.csv")
    comparison = choices.loc[choices.scope.eq("fleet")].sort_values("rank")
    ablation = comparison.drop_duplicates(["family", "history", "machine_id"])
    calibration = pd.read_csv(frozen / "validation_metrics.csv")
    validation = calibration.loc[calibration.role.eq("policy_validation") & calibration.scale.eq("calibrated") & calibration.model.eq(selected)].iloc[0]
    rule = result["persistence_fixed_rule"]
    anomaly = tables["anomaly_summary"][0]
    utility = result["utility"]
    disposition = "GO for an experimental replay forecast" if utility["go"] else "NO-GO for an operational alert claim"
    plot_ranking(tables, result, folder)
    plot_confusion(result, folder)
    plot_calibration(tables, folder)
    plot_policy(lock, result, folder, frozen)
    plot_strata(tables, selected, folder)
    plot_importance(tables, folder)
    plot_anomaly(lock, tables, folder)

    metrics_header = ("Model", "AP", "ROC-AUC", "Brier", "Log loss", "Precision", "Recall", "F1", "False alerts / 100", "Alert rate")
    parts = [
        "# Gate B historical experiment",
        f"**{disposition}.** The training folds selected `{frozen_model['candidate']['candidate']}`. The final test used the frozen model and policy. "
        f"The model reached AP {fmt(summary['average_precision'])}, Brier {fmt(summary['brier'], 4)} and recall {percentage(summary['recall'])} "
        f"at {fmt(summary['false_alerts_per_100'], 2)} false alerts per 100 evaluable machine-hours.",
        "## Model selection and calibration",
        "Each row shows the strongest setting within that configuration using the unweighted mean AP of the three training folds. "
        "The feature history covers exact trailing clock-hour windows. Machine ID allows the fitted model to condition on these five units.",
        table(("Family", "Trailing history", "Machine ID", "Setting", "Mean fold AP"), (
            (MODEL_NAMES[r.family], "Included" if r.history else "Recent only", "Included" if r.machine_id else "Pooled", r.setting, fmt(r.mean_fold_ap, 4))
            for r in ablation.itertuples()
        )),
        "[Frozen model and cohort lock](../frozen/lock.json) · [Expanding fold support](../frozen/fold_counts.csv) · "
        "[Fold scores](../frozen/fold_scores.csv) · [Validation metrics](../frozen/validation_metrics.csv)",
        "## Locked-test performance",
        table(metrics_header, (model_line(name, measured) for name, measured in result["test"].items())),
        f"The fixed persistence rule of at least 600 downtime seconds in the previous hour reached precision {percentage(rule['precision'])}, "
        f"recall {percentage(rule['recall'])}, and {fmt(rule['false_alerts_per_100'], 2)} false alerts per 100 evaluable hours. "
        "The persistence row above uses its continuous prior downtime score with sigmoid calibration and the common budget policy.",
        "![Test precision-recall and ROC curves](ranking.png)",
        "![Probability reliability curves](calibration.png)",
        table(("Model", "Raw Brier", "Calibrated Brier", "Raw log loss", "Calibrated log loss"), (
            (MODEL_NAMES[r["model"]], fmt(r["brier"], 4), fmt(result["test"][r["model"]]["brier"], 4),
             fmt(r["log_loss"], 4), fmt(result["test"][r["model"]]["log_loss"], 4)) for r in tables["uncalibrated_metrics"]
        )),
        f"The selected model's 95% block-bootstrap interval is {interval(tables, 'fleet', selected, 'average_precision')} for AP and "
        f"{interval(tables, 'fleet', selected, 'false_alerts_per_100')} for false alerts per 100. Its paired AP gain over persistence has "
        f"a 95% interval of {interval(tables, 'fleet', selected, 'ap_minus_persistence')}. The bootstrap resamples UTC weeks within each machine.",
        "## Data quality and machine performance",
        table(("Scope", "Grid origins", "Past-eligible", "Abstentions", "Unknown outcomes", "Evaluable", "Positive"), (
            (row["scope"], row["origins"], row["past_eligible"], row["abstentions"], row["unknown_target"], row["evaluable"], row["positives"])
            for row in tables["test_coverage"]
        )),
        table(("Machine", "Evaluable", "Positive", "AP", "AP 95% interval", "Brier", "Precision", "Recall", "Alerts", "False alerts / 100"), (
            (r.group, r.n, r.positives, fmt(r.average_precision), interval(tables, r.group, selected, "average_precision"), fmt(r.brier, 4),
             percentage(r.precision), percentage(r.recall), r.alerts, fmt(r.false_alerts_per_100, 2)) for r in heldout_machine.itertuples()
        )),
        table(("Pre-origin state", "Evaluable", "Positive", "AP", "Recall", "False alerts / 100"), (
            (r.group, r.n, r.positives, fmt(r.average_precision), percentage(r.recall), fmt(r.false_alerts_per_100, 2))
            for r in ongoing.itertuples()
        )),
        "Undefined metrics appear as dashes. Machine macro averages weight machines equally and use only defined values for each metric. "
        "Continuing downtime and predicting burden from another state can have different operational uses.",
        "![Per-machine AP and monthly alert burden](test_strata.png)",
        "[All machine, monthly and ongoing-stop slices](test_slices.csv) · [Macro averages](machine_macro.csv) · [Block intervals](intervals_95.csv)",
        "## Transfer to an excluded machine",
        "Each row has its own training-fold winner, four-machine calibration and four-machine frozen policy. The row uses the excluded machine's final period.",
        table(("Held-out unit", "Family", "Evaluable", "Positive", "AP", "Brier", "Recall", "False alerts / 100"), (
            (r["machine"], MODEL_NAMES[r["family"]], r["n"], r["positives"], fmt(r["average_precision"]), fmt(r["brier"], 4),
             percentage(r["recall"]), fmt(r["false_alerts_per_100"], 2)) for r in tables["transfer_metrics"]
        )),
        "## Utility decision and frozen policy",
        table(("Criterion", "Result"), ((name.replace("_", " "), "Pass" if passed else "Fail") for name, passed in utility["checks"].items())),
        "![Validation threshold trade-off with locked test point](threshold_policy.png)",
        "![Test confusion matrices at frozen policies](confusion.png)",
        "[Threshold report](THRESHOLD_POLICY.md) · [Full validation threshold sweep](../frozen/threshold_tradeoff.csv)",
        "## Explanations",
        f"{result['explanation_method']} covers {result['explained_origins']:,} past-eligible test origins. The maximum absolute raw-margin "
        f"additivity error is {result['max_shap_additivity_error']:.3g}. Signed effects explain the raw log-odds relative to the frozen training reference. "
        "The shown probability comes from the separate calibration stage. Permuted groups preserve the jointly shuffled fields and the within-machine structure for operating features.",
        "![Grouped permutation importance](importance.png)",
        table(("Retrospective example", "Machine", "Origin UTC", "Calibrated probability", "Previous downtime seconds", "Outcome"), (
            (r.case, r.equipment_ID, r.prediction_origin, percentage(r.probability), fmt(r.downtime_seconds_1h, 1), int(r.label))
            for r in tables["retrospective_examples"].itertuples()
        )),
        "[Example positive and negative contributions](example_contributions.csv) · [Past-hour alarm evidence](example_alarm_evidence.csv) · "
        "[Standardized logistic coefficients](logistic_coefficients.csv)",
        "## Separate unusualness score",
        f"Isolation Forest flagged {anomaly['flagged']:,} of {anomaly['eligible']:,} test origins ({percentage(anomaly['flag_rate'])}) at the fixed validation cutoff. "
        f"Among flags with available outcomes, {anomaly['positive_and_flagged']:,} of {anomaly['flagged_known_targets']:,} reached the downtime burden. "
        "This describes overlap with the downtime label. No verified anomaly ground truth is available.",
        "![Isolation Forest flag rates by machine and month](anomaly.png)",
        "[Anomaly stability and overlap](anomaly_summary.csv) · [Highest-score example by machine](anomaly_examples.csv)",
    ]
    (folder / "EXPERIMENT.md").write_text("\n\n".join(parts) + "\n", encoding="utf-8")

    threshold = frozen_model["threshold"]
    threshold_display = "No operating cutoff" if threshold is None else f"`{threshold:.17g}`"
    (folder / "THRESHOLD_POLICY.md").write_text("\n\n".join([
        "# Frozen historical alert policy",
        f"**Model** · `{frozen_model['model_version']}`  \n**Validation-selected cutoff** · {threshold_display}",
        "The July–August period selects maximum recall among cutoffs with at most ten false alerts per 100 evaluable machine-hours. "
        "Precision and then the higher cutoff resolve ties. The alert convention is calibrated score at or above the cutoff. "
        "Eligibility remains based on the preceding hour, and retrospective outcome availability enters evaluation only.",
        table(("Partition", "Evaluable", "Positive", "Alerts", "Precision", "Recall", "False alerts / 100"), (
            (name, int(r["n"]), int(r["positives"]), int(r["alerts"]), percentage(r["precision"]), percentage(r["recall"]), fmt(r["false_alerts_per_100"], 2))
            for name, r in (("July–August validation", validation), ("Locked test", summary))
        )),
        f"**Disposition** · {disposition}. Published alert indicators in the local evaluation artifacts are historical policy decisions. "
        "See the experiment report for utility criteria and machine-specific outcomes.",
        "[Frozen threshold sweep](../frozen/threshold_tradeoff.csv) · [Policy curve](threshold_policy.png)",
    ]) + "\n", encoding="utf-8")

    guidance = "Use as an experimental historical forecast with the measured limitations and human review." if utility["go"] else (
        "Use a retrospective benchmark, observed-evidence exploration and separately labeled anomaly scores. "
        "Treat the probability and historical policy as research outputs."
    )
    (folder / "MODEL_CARD.md").write_text("\n\n".join([
        "# PIADE downtime-burden model card",
        f"**Model** · `{frozen_model['model_version']}`  \n**Data** · `{lock['data']['data_version']}`  \n**Owner** · Anton Thai",
        f"**Intended use** · {guidance}",
        "The target is at least 600 observed seconds of logged downtime in the following UTC clock hour on a machine with an eligible recent operating hour. "
        "The target can include continued downtime. PIADE provides five anonymized machines and archival event intervals. The replay assumes state visibility at interval start. "
        "Event-delivery latency, causes of observation gaps, verified component failures and OEM alarm definitions require independent evidence.",
        f"The chosen `{frozen_model['candidate']['candidate']}` uses {len(frozen_model['candidate']['numeric'])} numeric inputs and "
        f"{len(frozen_model['candidate']['categorical'])} categorical inputs. It was fitted during the training period, calibrated on May–June 2021 and "
        "paired with a threshold chosen in July–August 2021. The candidate comparisons and the exact input schema are in the frozen lock.",
        table(metrics_header, (model_line(selected, summary),)),
        f"Test support includes {summary['n']:,} evaluable origins and {summary['positives']:,} positives. "
        f"There were {result['test_coverage'][0]['unknown_target']:,} otherwise eligible origins with unknown next-hour outcomes. "
        "Machine prevalence, risk calibration and alert burden vary. Transfer evaluation covers only these five archival machines and periods.",
        f"**Utility disposition** · {disposition}. [Threshold policy](THRESHOLD_POLICY.md) · [Per-machine metrics and uncertainty](EXPERIMENT.md)",
        f"**Explanations** · {result['explanation_method']} explains model score contributions in raw log-odds relative to training. "
        "Correlated operating measurements can share explanatory weight. Maintenance diagnosis needs verified physical evidence.",
        "**Anomaly score** · The independently fitted Isolation Forest scores unusual feature patterns against training observations. "
        "Its validation percentile sets an illustrative operating point. The score has no probability calibration or verified anomaly labels.",
        "**Reproducibility** · Version, input hashes, seed, fold dates, estimator settings, calibration and policy are in the [frozen lock](../frozen/lock.json). "
        "The [test-access record](../test_access.jsonl) ties the test read to that lock.",
    ]) + "\n", encoding="utf-8")
