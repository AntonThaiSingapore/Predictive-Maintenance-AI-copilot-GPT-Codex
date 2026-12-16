import { BookOpen, Database, Gauge, ShieldCheck } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import review from "@/lib/downtime-review.json";
import { count, pct, shortUtc } from "@/lib/format";
import { manifest } from "@/server/store";

export const metadata: Metadata = { title: "Methodology" };
export const dynamic = "force-dynamic";

export default async function MethodologyPage() {
	const info = await manifest();
	return (
		<div className="wrap content-page">
			<div className="page-title">
				<div className="section-meta">
					<BookOpen size={16} aria-hidden="true" /> Portfolio case study
				</div>
				<h1>Operational downtime risk forecasting &amp; Industrial AI Copilot</h1>
				<p>
					A machine does not necessarily change directly from normal operation
					to major breakdown. It may first experience repeated short stops,
					abnormal operating patterns or performance deterioration. This model
					attempts to learn these relationships statistically.
				</p>
				<p>
					The model is best described as a{" "}
					<strong>short-horizon operational downtime risk forecasting model</strong>.
					It estimates the probability of at least {info.targetSeconds / 60}{" "}
					minutes of logged unplanned downtime in the next clock hour.
				</p>
			</div>
			<div className="method-grid">
				<section className="card panel">
					<Database size={24} className="panel-icon" aria-hidden="true" />
					<h2>Reconstruct the clock</h2>
					<p>
						Clip every recorded interval to UTC hour boundaries. Count the union
						of covered time and retain gaps and overlapping observations
						explicitly.
					</p>
					<p>
						Eligibility uses the preceding hour. The target uses at least{" "}
						{info.targetSeconds / 60} minutes of logged downtime in the
						following hour.
					</p>
				</section>
				<section className="card panel">
					<Gauge size={24} className="panel-icon" aria-hidden="true" />
					<h2>Freeze the forecast</h2>
					<p>
						Expanding training folds selected logistic regression. May–June
						calibrated the score. July–August selected its{" "}
						{pct(info.threshold, 3)} cutoff.
					</p>
					<p>
						Linear SHAP measures contributions on the raw log-odds scale.
						Isolation Forest scores unusual feature combinations separately.
					</p>
					<Link href="/validation">Review measured performance ↗</Link>
				</section>
				<section className="card panel">
					<ShieldCheck size={24} className="panel-icon" aria-hidden="true" />
					<h2>Set the evidence boundary</h2>
					<p>
						Replay forecasts and observed evidence end at the selected origin.
						Events spanning the cutoff display their accrued duration and an
						open end.
					</p>
					<p>
						The Copilot builds briefings from bounded read-only tools.
						OpenRouter can assist with question routing or evidence ordering
						when enabled. Revealed outcomes stay in retrospective mode.
					</p>
				</section>
				<section className="card panel">
					<BookOpen size={24} className="panel-icon" aria-hidden="true" />
					<h2>Interpret the limits</h2>
					<p>
						The generic production dataset contains anonymized machine states
						and alarm codes. Alarm meanings, delivery latency and component
						failure mechanisms require additional evidence.
					</p>
					<p>
						The historical replay assumes state changes are observable when the
						recorded interval starts.
					</p>
				</section>
			</div>
			<section className="card panel content-card" aria-labelledby="data-versions">
				<div className="panel-heading">
					<div>
						<h2 id="data-versions">Data and versions</h2>
						<p>Generic production dataset</p>
					</div>
				</div>
				<dl className="method-details">
					<dt>Available origins</dt>
					<dd>
						{shortUtc(info.firstOrigin)} – {shortUtc(info.lastOrigin)}
					</dd>
					<dt>Data export</dt>
					<dd>
						<code>{info.dataVersion}</code>
					</dd>
					<dt>Frozen model</dt>
					<dd>
						<code>{info.modelVersion}</code>
					</dd>
					<dt>Transformation</dt>
					<dd>{info.attribution.transformation}</dd>
				</dl>
				<p className="small-note">
					Across {count(review.gap_output.unobserved_hours)} unobserved
					machine-hours, the raw log has {review.gap_output.hours_with_raw_po}{" "}
					hours with a recorded output-counter snapshot, and the hourly extract
					has {review.gap_output.published_keys} matching rows. Counter snapshots
					can differ across a gap. Production activity and quantity within the
					missing hour remain unknown.
				</p>
				<div className="method-links">
					<a href={info.attribution.mirror}>Dataset provenance ↗</a>
					<a href="https://antonthai.dev">Anton Thai’s portfolio ↗</a>
				</div>
			</section>
			<section className="card panel content-card" aria-labelledby="major-stop-heading">
				<div className="panel-heading">
					<div>
						<h2 id="major-stop-heading">Feasibility of longer forecasts</h2>
						<p>New unplanned stops lasting more than 60 continuous minutes</p>
					</div>
				</div>
				<div className="table-scroll">
					<table>
						<thead>
							<tr>
								<th>Horizon</th>
								<th>Evaluable holdout origins</th>
								<th>Positive origins</th>
								<th>Distinct first stops</th>
							</tr>
						</thead>
						<tbody>
							{review.major_stop_support.by_horizon.map(({ hours, periods }) => {
								const test = periods.find(({ period }) => period === "test");
								if (!test) return null;
								return (
									<tr key={hours}>
										<th scope="row">{hours} hours</th>
										<td>{count(test.evaluable)}</td>
										<td>{count(test.positives)}</td>
										<td>{count(test.distinct_first_onsets)}</td>
									</tr>
								);
							})}
						</tbody>
					</table>
				</div>
				<p className="small-note">
					These are label counts. Several origin times can refer to the same stop.
					Coverage requirements limit support as the forecast window grows. The
					application serves the validated next-hour forecast.
				</p>
			</section>
		</div>
	);
}
