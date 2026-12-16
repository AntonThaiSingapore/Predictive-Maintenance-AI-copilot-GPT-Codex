"use client";

import {
	Activity,
	CalendarDays,
	ChevronLeft,
	ChevronRight,
	CircleHelp,
	Clock3,
	Layers3,
} from "lucide-react";
import Link from "next/link";
import { type FormEvent, useRef, useState } from "react";
import type { Machine, ReplayInfo, ReplaySnapshot } from "@/lib/contracts";
import {
	HOUR_MS,
	minText,
	pct,
	shortUtc,
	STATUS_NAMES,
	utc,
} from "@/lib/format";
import { CopilotPanel } from "./CopilotPanel";
import { MachinePanel } from "./MachinePanel";

const hours = Array.from({ length: 24 }, (_, i) => String(i).padStart(2, "0"));

export function ReplayConsole({
	initial,
	info,
}: {
	initial: ReplaySnapshot;
	info: ReplayInfo;
}) {
	const [data, setData] = useState(initial);
	const [date, setDate] = useState(initial.at.slice(0, 10));
	const [hour, setHour] = useState(initial.at.slice(11, 13));
	const [pending, setPending] = useState(false);
	const [error, setError] = useState("");
	const request = useRef<AbortController | null>(null);
	const at = Date.parse(data.at);
	const activeCount = data.fleet.filter(
		(machine) => machine.probability !== null,
	).length;
	const activeAlerts = data.fleet.filter((machine) => machine.alert).length;

	async function load(nextAt: string, machine: Machine) {
		// Swap the entire origin atomically. The current chat and retrospective
		// pane are keyed to the loaded context, so stale answers cannot follow it.
		request.current?.abort();
		const controller = new AbortController();
		request.current = controller;
		setPending(true);
		setError("");
		const query = new URLSearchParams({ at: nextAt, machine });
		try {
			const response = await fetch(`/api/replay?${query}`, {
				signal: controller.signal,
			});
			const result = await response.json();
			if (!response.ok) throw new Error(result.error);
			const next = result as ReplaySnapshot;
			setData(next);
			setDate(next.at.slice(0, 10));
			setHour(next.at.slice(11, 13));
			window.history.replaceState(null, "", `/?${query}`);
		} catch (failure) {
			if (!controller.signal.aborted)
				setError(
					failure instanceof Error
						? failure.message
						: "Could not load this origin.",
				);
		} finally {
			if (!controller.signal.aborted) setPending(false);
		}
	}

	function submit(event: FormEvent<HTMLFormElement>) {
		event.preventDefault();
		void load(`${date}T${hour}:00:00Z`, data.selected);
	}

	return (
		<div className="wrap replay-page">
			<section className="replay-intro" aria-labelledby="replay-title">
				<div>
					<div className="section-meta">
						<span className="archive-dot" /> Historical holdout · Sep 2021–Jan
						2022
					</div>
					<h1 id="replay-title">Machine risk monitoring</h1>
					<p>
						Explore the risk of at least {info.targetSeconds / 60} minutes of
						unplanned downtime in the next clock hour. Every forecast uses the
						evidence available at its replay origin.
					</p>
				</div>
				<div className="replay-intro-actions">
					<Link href="/walkthrough">Start the guided demo ↗</Link>
					<div className="origin-stamp">
						<Clock3 size={18} aria-hidden="true" />
						<div>
							<span>Viewing origin</span>
							<time dateTime={data.at}>{shortUtc(data.at)}</time>
						</div>
					</div>
				</div>
			</section>

			<section className="card replay-control" aria-label="Replay controls">
				<form className="origin-form" onSubmit={submit}>
					<div className="field">
						<label htmlFor="replay-date">
							<CalendarDays size={15} aria-hidden="true" /> UTC date
						</label>
						<input
							type="date"
							id="replay-date"
							required
							min={info.firstOrigin.slice(0, 10)}
							max={info.lastOrigin.slice(0, 10)}
							value={date}
							onChange={(event) => setDate(event.target.value)}
						/>
					</div>
					<div className="field">
						<label htmlFor="replay-hour">Hour</label>
						<select
							id="replay-hour"
							value={hour}
							onChange={(event) => setHour(event.target.value)}
						>
							{hours.map((item) => (
								<option key={item} value={item}>
									{item}:00
								</option>
							))}
						</select>
					</div>
					<button className="button primary" type="submit" disabled={pending}>
						Apply origin
					</button>
					<fieldset className="stepper">
						<legend className="sr-only">Step one clock hour</legend>
						<button
							type="button"
							className="icon-button"
							aria-label="Previous UTC hour"
							disabled={pending || at <= Date.parse(info.firstOrigin)}
							onClick={() => void load(utc(at - HOUR_MS), data.selected)}
						>
							<ChevronLeft size={18} aria-hidden="true" />
						</button>
						<button
							type="button"
							className="icon-button"
							aria-label="Next UTC hour"
							disabled={pending || at >= Date.parse(info.lastOrigin)}
							onClick={() => void load(utc(at + HOUR_MS), data.selected)}
						>
							<ChevronRight size={18} aria-hidden="true" />
						</button>
					</fieldset>
				</form>
				<div className="fleet-tally" aria-live="polite">
					<span>
						<Layers3 size={16} aria-hidden="true" />
						<strong>{activeCount}/5</strong> with forecast
					</span>
					<span className="tally-rule" />
					<span>
						<Activity size={16} aria-hidden="true" />
						<strong>{activeAlerts}</strong> historical alert
						{activeAlerts === 1 ? "" : "s"}
					</span>
				</div>
			</section>
			{pending && (
				<p className="feedback" role="status">
					Loading replay origin…
				</p>
			)}
			{error && (
				<p className="feedback error" role="alert">
					{error} Showing {shortUtc(data.at)}.
				</p>
			)}

			<section
				className="fleet-section"
				aria-labelledby="fleet-title"
				aria-busy={pending}
			>
				<div className="section-heading">
					<h2 id="fleet-title">Machines</h2>
					<span>Ranked by calibrated risk at the selected hour</span>
				</div>
				<div className="fleet-grid">
					{data.fleet.map((machine) => (
						<button
							key={machine.machine}
							type="button"
							className={`card machine-tile ${machine.machine === data.selected ? "selected-tile" : ""}`}
							aria-pressed={machine.machine === data.selected}
							disabled={pending}
							onClick={() => void load(data.at, machine.machine)}
						>
							<div className="tile-top">
								<strong>{machine.machine}</strong>
								<span
									className={`status ${machine.alert ? "alert" : machine.probability === null ? "muted" : "ready"}`}
								>
									{machine.alert
										? "Alert"
										: machine.probability === null
											? "Unavailable"
											: "Below cutoff"}
								</span>
							</div>
							<div className="tile-score">
								{pct(machine.probability)}
								<span>
									{machine.probability === null
										? STATUS_NAMES[machine.reason]
										: "next-hour risk"}
								</span>
							</div>
							<div className="tile-bottom">
								<span>{minText(machine.downtimeSeconds)} downtime</span>
								<span>{pct(machine.coverageSeconds / 3600, 0)} covered</span>
							</div>
						</button>
					))}
				</div>
			</section>

			<div className="workspace-grid">
				<MachinePanel
					data={data}
					info={info}
					key={`view-${data.selected}-${data.at}`}
				/>
				<aside className="side-column" aria-label="Replay Copilot and guidance">
					<CopilotPanel
						key={`historical-${data.selected}-${data.at}`}
						selection={{
							mode: "historical",
							at: data.at,
							machine: data.selected,
						}}
					/>
					<div className="card caveat">
						<CircleHelp size={18} aria-hidden="true" />
						<div>
							<h3>Read the operating point in context</h3>
							<p>
								The forecast estimates logged downtime burden. It includes
								continuing stops. Compare alert workload and recall for each
								machine.
							</p>
							<Link href="/validation">
								See machine-level validation <span aria-hidden="true">↗</span>
							</Link>
						</div>
					</div>
				</aside>
			</div>
		</div>
	);
}
