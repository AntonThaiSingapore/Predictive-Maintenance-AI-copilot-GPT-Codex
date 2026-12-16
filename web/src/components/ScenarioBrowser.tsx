"use client";

import { FlaskConical } from "lucide-react";
import { useState } from "react";
import { STATE_NAMES } from "@/lib/format";
import { SCENARIOS } from "@/lib/scenarios";
import { CopilotPanel } from "./CopilotPanel";

export function ScenarioBrowser() {
	const [scenario, setScenario] = useState(SCENARIOS[0]);
	let minute = 0;
	const segments = scenario.segments.map((segment) => {
		const startMinute = minute;
		minute += segment.minutes;
		return { ...segment, startMinute };
	});
	return (
		<>
			<fieldset className="scenario-selector">
				<legend className="sr-only">Choose a fictional scenario</legend>
				{SCENARIOS.map((item) => (
					<button
						key={item.id}
						type="button"
						className="button secondary"
						aria-pressed={item.id === scenario.id}
						onClick={() => setScenario(item)}
					>
						{item.name}
					</button>
				))}
			</fieldset>
			<div className="workspace-grid">
				<section
					className="card panel scenario-detail"
					aria-labelledby="scenario-title"
				>
					<div className="panel-heading">
						<div>
							<h2 id="scenario-title">{scenario.name}</h2>
							<p>{scenario.description}</p>
						</div>
						<span className="status simulation">
							<FlaskConical size={14} aria-hidden="true" /> Fictional
						</span>
					</div>
					<h3>Simulated hour · 1 Jan 2030, 09:00–10:00 UTC</h3>
					<div
						className="sim-timeline"
						role="img"
						aria-label={`Fictional segments for ${scenario.name}. See the table for durations.`}
					>
						{segments.map((segment) => (
							<span
								key={segment.startMinute}
								className={
									segment.state === "unknown"
										? "gap-pattern"
										: `state-${segment.state}`
								}
								style={{ flexGrow: segment.minutes }}
								title={`${segment.minutes} minutes · ${segment.state}`}
							/>
						))}
					</div>
					<div className="table-scroll">
						<table>
							<thead>
								<tr>
									<th>State</th>
									<th>Fictional minutes</th>
									<th>Neutral code</th>
								</tr>
							</thead>
							<tbody>
								{segments.map((segment) => (
									<tr key={segment.startMinute}>
										<th>
											{segment.state === "unknown"
												? "Unknown"
												: STATE_NAMES[segment.state]}
										</th>
										<td>{segment.minutes}</td>
										<td>{segment.code ?? "—"}</td>
									</tr>
								))}
							</tbody>
						</table>
					</div>
					<p className="small-note">
						{scenario.assumption} These scenarios are for walkthroughs. Training
						and evaluation use historical production records.
					</p>
				</section>
				<aside>
					<CopilotPanel
						key={scenario.id}
						selection={{ mode: "synthetic", scenario: scenario.id }}
					/>
				</aside>
			</div>
		</>
	);
}
