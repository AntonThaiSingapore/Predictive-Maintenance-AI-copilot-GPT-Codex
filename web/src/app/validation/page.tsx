import { ChartNoAxesCombined, CircleCheck, TriangleAlert } from "lucide-react";
import type { Metadata } from "next";
import Image from "next/image";
import type { Figure } from "@/lib/contracts";
import { MachinePolicyStudy } from "@/components/MachinePolicyStudy";
import { count, MODEL_NAMES, pct } from "@/lib/format";
import { manifest, readValidation } from "@/server/store";

export const metadata: Metadata = { title: "Validation" };
export const dynamic = "force-dynamic";

const figures: { key: Figure; title: string; alt: string }[] = [
	{
		key: "ranking",
		title: "Ranking performance",
		alt: "Precision–recall and ROC curves on the locked test for prevalence, persistence, logistic regression and XGBoost.",
	},
	{
		key: "calibration",
		title: "Probability reliability",
		alt: "Uncalibrated and calibrated reliability curves with observed positive rates by score bin.",
	},
	{
		key: "threshold_policy",
		title: "Frozen alert policy",
		alt: "July–August recall versus false alerts with the frozen validation point and test performance marked.",
	},
	{
		key: "confusion",
		title: "Historical decisions",
		alt: "Confusion matrices for each of the four models at their frozen policies.",
	},
	{
		key: "test_strata",
		title: "Variation over time",
		alt: "Average precision by machine and locked-test false-alert burden by month.",
	},
	{
		key: "importance",
		title: "Grouped permutation evidence",
		alt: "Average precision loss on the test when groups of features are permuted.",
	},
	{
		key: "anomaly",
		title: "Unusualness flag stability",
		alt: "Isolation Forest flag rates across machines and months at its fixed validation percentile.",
	},
];

function number(value: number | null, digits = 3) {
	return value === null ? "—" : value.toFixed(digits);
}

export default async function ValidationPage() {
	const [info, data] = await Promise.all([manifest(), readValidation()]);
	const result = data.test[info.modelFamily];
	const cohort = data.coverage.find((row) => row.scope === "fleet");
	const machines = data.slices.filter(
		(row) => row.model === info.modelFamily && row.scope === "machine",
	);
	const uncertainty = data.intervals.find(
		(row) =>
			row.scope === "fleet" &&
			row.model === info.modelFamily &&
			row.metric === "average_precision",
	);
	const anomaly = data.anomaly.find((row) => row.scope === "fleet");
	return (
		<div className="wrap content-page">
			<div className="page-title">
				<div className="section-meta">
					<ChartNoAxesCombined size={16} aria-hidden="true" /> Locked historical
					test
				</div>
				<h1>Model validation</h1>
				<p>
					Compare the frozen operating point with the same-machine historical
					baselines and inspect where alert workload changes.
				</p>
			</div>
			<div className="metric-strip">
				<div className="card stat">
					<span>Average precision</span>
					<strong>{number(result.average_precision)}</strong>
					<small>
						95% time-block interval{" "}
						{uncertainty
							? `${number(uncertainty.lower_95)}–${number(uncertainty.upper_95)}`
							: "—"}
					</small>
				</div>
				<div className="card stat">
					<span>Recall at frozen cutoff</span>
					<strong>{pct(result.recall)}</strong>
					<small>{count(result.tp)} positive hours flagged</small>
				</div>
				<div className="card stat">
					<span>False alerts / 100 hours</span>
					<strong>{number(result.false_alerts_per_100, 2)}</strong>
					<small>Evaluable test hours</small>
				</div>
				<div className="card stat">
					<span>Evaluable test origins</span>
					<strong>{count(result.n)}</strong>
					<small>{count(result.positives)} known positives</small>
				</div>
			</div>
			<section
				className="card panel content-card"
				aria-labelledby="baseline-heading"
			>
				<div className="panel-heading">
					<div>
						<h2 id="baseline-heading">Locked-test comparisons</h2>
						<p>Same {count(result.n)} labeled origins for all scores</p>
					</div>
					<span className={`status ${info.utilityGo ? "ready" : "muted"}`}>
						{info.utilityGo ? (
							<CircleCheck size={14} aria-hidden="true" />
						) : (
							<TriangleAlert size={14} aria-hidden="true" />
						)}
						{info.utilityGo ? "Fleet gate passed" : "Experimental benchmark"}
					</span>
				</div>
				<div className="table-scroll">
					<table>
						<thead>
							<tr>
								<th>Model</th>
								<th>AP</th>
								<th>ROC-AUC</th>
								<th>Brier</th>
								<th>Precision</th>
								<th>Recall</th>
								<th>False alerts / 100</th>
							</tr>
						</thead>
						<tbody>
							{Object.entries(data.test).map(([name, row]) => (
								<tr
									key={name}
									className={
										name === info.modelFamily ? "highlight-row" : undefined
									}
								>
									<th>
										{MODEL_NAMES[name]}{" "}
										{name === info.modelFamily && (
											<small>· selected in training</small>
										)}
									</th>
									<td>{number(row.average_precision)}</td>
									<td>{number(row.roc_auc)}</td>
									<td>{number(row.brier, 4)}</td>
									<td>{pct(row.precision)}</td>
									<td>{pct(row.recall)}</td>
									<td>{number(row.false_alerts_per_100, 2)}</td>
								</tr>
							))}
						</tbody>
					</table>
				</div>
				<p className="small-note">
					The selected model and cutoff were set before the final test. The
					false-alert denominator is 100 past-eligible hours with known
					next-hour outcomes.
				</p>
			</section>
			<section
				className="card panel content-card"
				aria-labelledby="machines-heading"
			>
				<div className="panel-heading">
					<div>
						<h2 id="machines-heading">Performance by machine</h2>
						<p>One shared cutoff of {pct(info.threshold, 3)}</p>
					</div>
				</div>
				<div className="table-scroll">
					<table>
						<thead>
							<tr>
								<th>Machine</th>
								<th>Evaluable</th>
								<th>Positives</th>
								<th>AP</th>
								<th>Recall</th>
								<th>False alerts / 100</th>
							</tr>
						</thead>
						<tbody>
							{machines.map((row) => (
								<tr key={row.group}>
									<th>{row.group}</th>
									<td>{count(row.n)}</td>
									<td>{count(row.positives)}</td>
									<td>{number(row.average_precision)}</td>
									<td>{pct(row.recall)}</td>
									<td
										className={
											(row.false_alerts_per_100 ?? 0) > 10
												? "over-budget"
												: undefined
										}
									>
										{number(row.false_alerts_per_100, 2)}
										{(row.false_alerts_per_100 ?? 0) > 10
											? " · above budget"
											: ""}
									</td>
								</tr>
							))}
						</tbody>
					</table>
				</div>
				{cohort && (
					<p className="small-note">
						{count(cohort.abstentions)} of {count(cohort.origins)} origins
						abstained. {count(cohort.unknown_target)} further eligible origins
						have unknown outcomes.
					</p>
				)}
			</section>
			<MachinePolicyStudy />
			<section className="figure-grid" aria-label="Measured validation figures">
				{figures.map((figure) => (
					<figure className="card panel metric-figure" key={figure.key}>
						<figcaption>
							<h2>{figure.title}</h2>
						</figcaption>
						<Image
							src={`/api/figure/${figure.key}`}
							width={1500}
							height={900}
							unoptimized
							alt={figure.alt}
						/>
					</figure>
				))}
			</section>
			<section
				className="card panel content-card"
				aria-labelledby="transfer-heading"
			>
				<h2 id="transfer-heading">Transfer to an excluded machine</h2>
				<p className="small-note">
					The remaining four machines were used to fit and calibrate each
					transfer model.
				</p>
				<div className="table-scroll">
					<table>
						<thead>
							<tr>
								<th>Machine</th>
								<th>Family</th>
								<th>Evaluable</th>
								<th>AP</th>
								<th>Recall</th>
							</tr>
						</thead>
						<tbody>
							{data.transfer.map((row) => (
								<tr key={row.machine}>
									<th>{row.machine}</th>
									<td>{MODEL_NAMES[row.family]}</td>
									<td>{count(row.n)}</td>
									<td>{number(row.average_precision)}</td>
									<td>{pct(row.recall)}</td>
								</tr>
							))}
						</tbody>
					</table>
				</div>
				{anomaly && (
					<p className="small-note">
						Isolation Forest flagged {count(anomaly.flagged)} of{" "}
						{count(anomaly.eligible)} eligible test origins.{" "}
						{count(anomaly.positive_and_flagged)} of{" "}
						{count(anomaly.flagged_known_targets)} flags with observed outcomes
						reached the downtime threshold.
					</p>
				)}
			</section>
		</div>
	);
}
