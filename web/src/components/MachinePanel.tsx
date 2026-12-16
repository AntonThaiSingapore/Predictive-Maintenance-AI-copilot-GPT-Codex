"use client";

import {
	Activity,
	ArrowDownRight,
	ArrowUpRight,
	Clock3,
	Eye,
	Gauge,
	List,
	Radio,
} from "lucide-react";
import { useState } from "react";
import {
	STATES,
	type OutcomeResponse,
	type ReplayInfo,
	type ReplaySnapshot,
	type TimelinePage,
} from "@/lib/contracts";
import {
	featureName,
	HOUR_MS,
	minText,
	pct,
	shortUtc,
	STATE_NAMES,
	STATUS_NAMES,
	utc,
} from "@/lib/format";

function StateHistory({ data }: { data: ReplaySnapshot }) {
	const previous = data.hours.at(-1);
	if (!previous) return null;
	return (
		<section
			className="card panel state-panel"
			aria-labelledby="states-heading"
		>
			<div className="panel-heading">
				<div>
					<h2 id="states-heading">{data.selected} · State history</h2>
					<p>12 completed UTC hours before the forecast</p>
				</div>
				<span
					className={`status ${previous.quality === "qualified" ? "ready" : "muted"}`}
				>
					{STATUS_NAMES[previous.quality]}
				</span>
			</div>
			<div className="history-kpis">
				<div>
					<span>Previous-hour downtime</span>
					<strong>{minText(previous.states.downtime)}</strong>
				</div>
				<div>
					<span>Previous-hour coverage</span>
					<strong>{pct(previous.coverageSeconds / 3600, 0)}</strong>
				</div>
				<div>
					<span>Observed stop entries</span>
					<strong>{previous.stopEntries ?? "—"}</strong>
				</div>
			</div>
			{previous.quality === "unobserved" && (
				<p className="small-note">
					The previous hour has no machine-state observations. Machine
					activity and output in that hour are unknown.
				</p>
			)}
			<div
				className="state-chart"
				role="img"
				aria-label={`State durations across the 12 hours ending ${shortUtc(data.at)}. Numeric values below the chart.`}
			>
				<div className="chart-y" aria-hidden="true">
					<span>60m</span>
					<span>30m</span>
					<span>0m</span>
				</div>
				<div className="chart-body" aria-hidden="true">
					<div className="chart-gridlines" />
					<div className="hour-columns">
						{data.hours.map((hour, index) => (
							<div className="chart-hour" key={hour.start}>
								<div
									className="bar-track"
									title={`${shortUtc(hour.start)} · ${STATUS_NAMES[hour.quality]} · ${minText(hour.states.downtime)} downtime`}
								>
									{STATES.map((state) => (
										<div
											key={state}
											className={`state-fill state-${state}`}
											style={{
												height: `${(100 * (hour.states[state] ?? 0)) / 3600}%`,
											}}
										/>
									))}
								</div>
								<span>{index % 2 === 0 ? hour.start.slice(11, 16) : ""}</span>
							</div>
						))}
					</div>
				</div>
			</div>
			<div className="legend">
				{STATES.map((state) => (
					<span key={state}>
						<i className={`state-${state}`} />
						{STATE_NAMES[state]}
					</span>
				))}
				<span>
					<i className="gap-pattern" />
					Unknown state time
				</span>
			</div>
			<details className="details">
				<summary>View hourly values and quality</summary>
				<div className="table-scroll">
					<table>
						<thead>
							<tr>
								<th>Clock hour (UTC)</th>
								<th>Quality</th>
								<th>Coverage</th>
								<th>Downtime</th>
								<th>Production</th>
								<th>Transitions</th>
							</tr>
						</thead>
						<tbody>
							{data.hours.map((hour) => (
								<tr key={hour.start}>
									<th>{shortUtc(hour.start)}</th>
									<td>{STATUS_NAMES[hour.quality]}</td>
									<td>{minText(hour.coverageSeconds)}</td>
									<td>{minText(hour.states.downtime)}</td>
									<td>{minText(hour.states.production)}</td>
									<td>{hour.transitions ?? "—"}</td>
								</tr>
							))}
						</tbody>
					</table>
				</div>
			</details>
		</section>
	);
}

function ForecastPanel({
	data,
	info,
}: {
	data: ReplaySnapshot;
	info: ReplayInfo;
}) {
	const forecast = data.origin.prediction;
	const targetEnd = utc(Date.parse(data.at) + HOUR_MS);
	if (!forecast)
		return (
			<section className="card panel" aria-labelledby="forecast-heading">
				<div className="panel-heading">
					<div>
						<h2 id="forecast-heading">Next-hour forecast</h2>
						<p>
							{shortUtc(data.at)} → {shortUtc(targetEnd)}
						</p>
					</div>
					<span className="status muted">Abstained</span>
				</div>
				<div className="empty-state">
					<Radio aria-hidden="true" size={22} />
					<strong>{STATUS_NAMES[data.origin.reason]}</strong>
					<p>
						This exact origin has no score. Eligibility requires a qualified
						previous hour and at least ten minutes of recent operation.
					</p>
				</div>
			</section>
		);
	const maxEffect = Math.max(
		0.1,
		...forecast.explanation.features.map((feature) => Math.abs(feature.margin)),
	);
	return (
		<section
			className="card panel forecast-panel"
			aria-labelledby="forecast-heading"
		>
			<div className="panel-heading">
				<div>
					<h2 id="forecast-heading">Next-hour forecast</h2>
					<p>
						{shortUtc(data.at)} → {shortUtc(targetEnd)}
					</p>
				</div>
				<span className={`status ${forecast.alert ? "alert" : "ready"}`}>
					{forecast.alert ? "Historical alert" : "Below cutoff"}
				</span>
			</div>
			<div className="forecast-kpis">
				<div>
					<Gauge size={18} aria-hidden="true" />
					<span>Calibrated risk</span>
					<strong>{pct(forecast.probability)}</strong>
				</div>
				<div>
					<Clock3 size={18} aria-hidden="true" />
					<span>Frozen alert cutoff</span>
					<strong>{pct(info.threshold)}</strong>
				</div>
				<div>
					<Activity size={18} aria-hidden="true" />
					<span>Separate unusualness score</span>
					<strong>{forecast.anomaly.score.toFixed(3)}</strong>
					<small>
						{forecast.anomaly.flagged ? "Above" : "Below"} cutoff{" "}
						{info.anomalyCutoff.toFixed(3)}
					</small>
				</div>
			</div>
			<div
				className="risk-bar"
				role="img"
				aria-label={`Risk ${pct(forecast.probability)} and cutoff ${pct(info.threshold)}`}
			>
				<span
					className={forecast.alert ? "filled-alert" : "filled-normal"}
					style={{ width: `${100 * forecast.probability}%` }}
				/>
				{info.threshold !== null && (
					<i style={{ left: `${100 * info.threshold}%` }} />
				)}
			</div>
			<p className="small-note">
				State before the forecast{" "}
				{data.origin.stateBefore
					? STATE_NAMES[data.origin.stateBefore]
					: "Unknown"}
				. Evidence age{" "}
				{data.origin.ageSeconds === null
					? "unknown"
					: `${data.origin.ageSeconds.toFixed(1)} seconds`}
				.
			</p>
			<div className="contributions">
				<div className="section-heading">
					<h3 id="forecast-contributions">What moved the score</h3>
					<span>Linear SHAP · raw log-odds</span>
				</div>
				{forecast.explanation.features.map((feature) => {
					const positive = feature.margin >= 0;
					return (
						<div className="effect" key={feature.id}>
							<span>
								{positive ? (
									<ArrowUpRight size={15} aria-hidden="true" />
								) : (
									<ArrowDownRight size={15} aria-hidden="true" />
								)}
								{featureName(feature.feature)}
							</span>
							<span className="effect-track" aria-hidden="true">
								<i
									className={positive ? "positive" : "negative"}
									style={{
										width: `${(100 * Math.abs(feature.margin)) / maxEffect}%`,
									}}
								/>
							</span>
							<strong className={positive ? "effect-up" : "effect-down"}>
								{positive ? "+" : ""}
								{feature.margin.toFixed(3)}
							</strong>
							<small>
								{feature.category_value ??
									(feature.numeric_value === null
										? "Missing history"
										: `${feature.numeric_value.toFixed(2)} ${feature.unit}`)}
							</small>
						</div>
					);
				})}
				<p className="small-note">
					Training reference {forecast.explanation.baseMargin.toFixed(3)}. Other
					effects {forecast.explanation.otherMargin.toFixed(3)}. Raw margin{" "}
					{forecast.explanation.rawMargin.toFixed(3)}. Calibration produces the
					probability shown above.
				</p>
			</div>
		</section>
	);
}

function AlarmPanel({ data }: { data: ReplaySnapshot }) {
	return (
		<section className="card panel" aria-labelledby="alarm-heading">
			<div className="panel-heading">
				<div>
					<h2 id="alarm-heading">Alarm history</h2>
					<p>Active alarm time and observed starts across the last 12 hours</p>
				</div>
			</div>
			{data.alarms.length ? (
				<div className="table-scroll">
					<table>
						<thead>
							<tr>
								<th>Code</th>
								<th>Active time</th>
								<th>Observed starts</th>
								<th>Censored starts</th>
								<th>Downtime time</th>
							</tr>
						</thead>
						<tbody>
							{data.alarms.map((alarm) => (
								<tr key={alarm.code}>
									<th>
										<code>{alarm.code}</code>
									</th>
									<td>{minText(alarm.seconds)}</td>
									<td>{alarm.starts}</td>
									<td>{alarm.censored}</td>
									<td>{minText(alarm.downtimeSeconds)}</td>
								</tr>
							))}
						</tbody>
					</table>
				</div>
			) : (
				<p className="small-note">
					This window has no coded alarm rows in usable observations. Check
					coverage for missing time.
				</p>
			)}
			<p className="small-note">
				Duration is clipped to the window. A first code after a gap can be
				active with an unknown start. OEM meanings are unavailable.
			</p>
		</section>
	);
}

function EvidencePanels({ data }: { data: ReplaySnapshot }) {
	const [page, setPage] = useState<TimelinePage | null>(null);
	const [outcome, setOutcome] = useState<OutcomeResponse | null>(null);
	const [windowHours, setWindowHours] = useState(1);
	const [timelineError, setTimelineError] = useState("");
	const [outcomeError, setOutcomeError] = useState("");
	const [pending, setPending] = useState(false);
	const [outcomePending, setOutcomePending] = useState(false);

	async function loadEvents(hours = windowHours, cursor = 0) {
		setPending(true);
		setTimelineError("");
		const q = new URLSearchParams({
			machine: data.selected,
			at: data.at,
			hours: String(hours),
			cursor: String(cursor),
		});
		try {
			const response = await fetch(`/api/timeline?${q}`);
			const result = await response.json();
			if (!response.ok) throw new Error(result.error);
			setPage(result as TimelinePage);
		} catch {
			setTimelineError("The timeline is unavailable for this window.");
		} finally {
			setPending(false);
		}
	}

	async function reveal() {
		// Outcomes use a separate route and local component state. The Copilot form
		// receives the origin and machine only and cannot read this result.
		setOutcomePending(true);
		setOutcomeError("");
		try {
			const q = new URLSearchParams({
				machine: data.selected,
				at: data.at,
				mode: "retrospective",
			});
			const response = await fetch(`/api/retrospective?${q}`);
			const result = await response.json();
			if (!response.ok) throw new Error(result.error);
			setOutcome(result as OutcomeResponse);
		} catch {
			setOutcomeError("The retrospective record could not be loaded.");
		} finally {
			setOutcomePending(false);
		}
	}

	return (
		<>
			<section className="card panel" aria-labelledby="timeline-heading">
				<div className="panel-heading">
					<div>
						<h2 id="timeline-heading">Event timeline</h2>
						<p>Observed raw intervals clipped at the replay cutoff</p>
					</div>
					<List className="panel-icon" size={20} aria-hidden="true" />
				</div>
				<div className="inline-tools">
					<label htmlFor="event-window">Lookback</label>
					<select
						id="event-window"
						value={windowHours}
						disabled={pending}
						onChange={(event) => {
							setWindowHours(Number(event.target.value));
							setPage(null);
						}}
					>
						<option value="1">1 hour</option>
						<option value="6">6 hours</option>
						<option value="24">24 hours</option>
					</select>
					<button
						type="button"
						className="button secondary"
						disabled={pending}
						onClick={() => void loadEvents()}
					>
						Load event rows
					</button>
				</div>
				{pending && (
					<p role="status" className="small-note">
						Loading event rows…
					</p>
				)}
				{timelineError && (
					<p role="alert" className="feedback error">
						{timelineError}
					</p>
				)}
				{page &&
					(page.events.length ? (
						<div className="table-scroll">
							<table>
								<thead>
									<tr>
										<th>Start (UTC)</th>
										<th>Observed through</th>
										<th>State</th>
										<th>Code</th>
										<th>Observed seconds</th>
									</tr>
								</thead>
								<tbody>
									{page.events.map((row) => (
										<tr key={row.id}>
											<td>{row.start.slice(0, 19).replace("T", " ")}</td>
											<td>
												{row.observedThrough.slice(0, 19).replace("T", " ")}
												{row.inProgress ? " · clipped" : ""}
											</td>
											<td>{STATE_NAMES[row.state]}</td>
											<td>
												<code>{row.code}</code>
											</td>
											<td>{row.seconds.toFixed(1)}</td>
										</tr>
									))}
								</tbody>
							</table>
						</div>
					) : (
						<p className="small-note">
							The archive contains no intersecting intervals in this window.
						</p>
					))}
				{page?.nextCursor != null && (
					<button
						type="button"
						className="button secondary pager"
						disabled={pending}
						onClick={() => void loadEvents(windowHours, page.nextCursor ?? 0)}
					>
						Next event page
					</button>
				)}
			</section>
			<section
				className="card panel retrospective"
				id="retrospective"
				aria-labelledby="retro-heading"
			>
				<div className="panel-heading">
					<div>
						<h2 id="retro-heading">Retrospective outcome</h2>
						<p>The realized next hour is revealed on request.</p>
					</div>
					<Eye size={20} className="panel-icon" aria-hidden="true" />
				</div>
				<button
					type="button"
					className="button secondary"
					disabled={outcomePending}
					onClick={() => (outcome ? setOutcome(null) : void reveal())}
				>
					{outcome
						? "Hide outcome"
						: outcomePending
							? "Loading outcome…"
							: "Reveal next-hour outcome"}
				</button>
				{outcomeError && (
					<p role="alert" className="feedback error">
						{outcomeError}
					</p>
				)}
				{outcome && (
					<div className="outcome-box" role="status">
						<strong>
							{outcome.outcome?.available
								? `${minText(outcome.outcome.downtime_seconds)} observed downtime`
								: "Outcome unavailable"}
						</strong>
						<p>
							{outcome.outcome?.available
								? `${outcome.outcome.label === 1 ? "Ten-minute burden reached" : "Below ten-minute burden"}. The target window ends at ${shortUtc(outcome.outcome.target_end)}.`
								: "This origin has no qualified retrospective outcome in the evaluation cohort."}
						</p>
					</div>
				)}
			</section>
		</>
	);
}

export function MachinePanel({
	data,
	info,
}: {
	data: ReplaySnapshot;
	info: ReplayInfo;
}) {
	return (
		<div className="main-column">
			<StateHistory data={data} />
			<ForecastPanel data={data} info={info} />
			<AlarmPanel data={data} />
			<EvidencePanels data={data} />
		</div>
	);
}
