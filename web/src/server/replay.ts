import { MACHINES, STATES } from "@/lib/contracts";
import type {
	AlarmTotal,
	Day,
	FleetRow,
	Hour,
	Machine,
	Manifest,
	Origin,
	ReplaySnapshot,
	TimedHour,
} from "@/lib/contracts";
import { HOUR_MS, utc } from "@/lib/format";
import { manifest, readDay } from "./store";

export class RequestError extends Error {
	constructor(
		message: string,
		readonly status = 400,
	) {
		super(message);
	}
}

export type ReplayContext = Readonly<{
	mode: "historical";
	machine: Machine;
	at: string;
	atMs: number;
	allowed: readonly Machine[];
	version: Manifest;
}>;

export function asMachine(value: unknown): Machine {
	const machine = MACHINES.find((id) => id === value);
	if (!machine)
		throw new RequestError("Choose one of the five replay machines.");
	return machine;
}

export async function replayContext(
	at: string | null,
	selected: unknown,
	scope: "machine" | "fleet" = "machine",
): Promise<ReplayContext> {
	const version = await manifest();
	const machine = asMachine(selected ?? version.defaultMachine);
	const origin = at ?? version.defaultOrigin;
	const atMs = Date.parse(origin);
	if (
		!Number.isFinite(atMs) ||
		atMs % HOUR_MS !== 0 ||
		origin !== utc(atMs) ||
		atMs < Date.parse(version.firstOrigin) ||
		atMs > Date.parse(version.lastOrigin)
	) {
		throw new RequestError(
			"Choose an exact UTC clock hour within the held-out replay.",
		);
	}
	// Tools receive a server-built, immutable scope. A question cannot widen it
	// to another machine, another origin or a longer history window.
	return Object.freeze({
		mode: "historical",
		machine,
		at: origin,
		atMs,
		allowed: scope === "fleet" ? MACHINES : Object.freeze([machine]),
		version,
	});
}

export function assertScope(context: ReplayContext, machine: Machine) {
	if (!context.allowed.includes(machine))
		throw new RequestError("That machine is outside this replay scope.", 403);
}

export function boundedInt(
	text: string | null,
	fallback: number,
	min: number,
	max: number,
): number {
	if (text === null) return fallback;
	if (!/^\d{1,4}$/.test(text) || Number(text) < min || Number(text) > max) {
		throw new RequestError(`Use a whole number from ${min} to ${max}.`);
	}
	return Number(text);
}

export function daysIntersecting(from: number, to: number) {
	const dayMs = 24 * HOUR_MS;
	const days: string[] = [];
	for (let day = Math.floor(from / dayMs) * dayMs; day < to; day += dayMs)
		days.push(utc(day).slice(0, 10));
	return days;
}

const emptyOrigin: Origin = {
	eligible: false,
	reason: "outside_span",
	evidenceAt: null,
	ageSeconds: null,
	stateBefore: null,
	prediction: null,
};
const emptyHour: Hour = {
	quality: "outside_span",
	coverageSeconds: 0,
	states: {
		production: null,
		performance_loss: null,
		idle: null,
		scheduled_downtime: null,
		downtime: null,
	},
	transitions: null,
	stopEntries: null,
	maxStopSeconds: null,
	alarms: [],
};

function hourKey(at: number) {
	return new Date(at).getUTCHours();
}

export async function exactOrigin(context: ReplayContext, machine: Machine) {
	assertScope(context, machine);
	const day = await readDay(machine, context.at.slice(0, 10));
	return day?.origins[hourKey(context.atMs)] ?? emptyOrigin;
}

export async function pastHours(
	context: ReplayContext,
	machine: Machine,
	lookback: number,
) {
	assertScope(context, machine);
	if (!Number.isInteger(lookback) || lookback < 1 || lookback > 24)
		throw new RequestError("Lookback must be 1 to 24 UTC hours.");
	const from = context.atMs - lookback * HOUR_MS;
	const dates = daysIntersecting(from, context.atMs);
	const loaded = await Promise.all(dates.map((day) => readDay(machine, day)));
	const index = new Map<string, Day | null>(
		dates.map((day, i) => [day, loaded[i]]),
	);
	return Array.from({ length: lookback }, (_, i) => {
		const start = from + i * HOUR_MS;
		const timestamp = utc(start);
		const item =
			index.get(timestamp.slice(0, 10))?.hours[hourKey(start)] ?? emptyHour;
		return { ...item, start: timestamp, end: utc(start + HOUR_MS) };
	});
}

export function summarize(hours: Awaited<ReturnType<typeof pastHours>>) {
	const alarms = new Map<string, AlarmTotal>();
	const sums = Object.fromEntries(STATES.map((state) => [state, 0])) as Record<
		string,
		number
	>;
	let coverage = 0;
	let usable = 0;
	let transitions = 0;
	let stopEntries = 0;
	let qualifiedHours = 0;
	for (const hour of hours) {
		coverage += hour.coverageSeconds;
		if (hour.quality === "qualified") qualifiedHours++;
		if (hour.states.production !== null) {
			usable += hour.coverageSeconds;
			transitions += hour.transitions ?? 0;
			stopEntries += hour.stopEntries ?? 0;
			for (const state of STATES) sums[state] += hour.states[state] ?? 0;
		}
		for (const item of hour.alarms) {
			const total = alarms.get(item.code) ?? {
				code: item.code,
				starts: 0,
				censored: 0,
				seconds: 0,
				downtimeSeconds: 0,
			};
			total.starts += item.starts;
			total.censored += item.censored;
			total.seconds += item.seconds;
			total.downtimeSeconds += item.downtime_seconds;
			alarms.set(item.code, total);
		}
	}
	return {
		coverage,
		usable,
		sums,
		transitions,
		stopEntries,
		qualifiedHours,
		alarms: [...alarms.values()].sort(
			(a, b) => b.seconds - a.seconds || a.code.localeCompare(b.code),
		),
	};
}

export async function snapshot(
	at: string | null,
	selected: unknown,
): Promise<ReplaySnapshot> {
	const context = await replayContext(at, selected, "fleet");
	const [fleet, history, origin] = await Promise.all([
		Promise.all(
			MACHINES.map(async (machine): Promise<FleetRow> => {
				const [record, previous] = await Promise.all([
					exactOrigin(context, machine),
					pastHours(context, machine, 1),
				]);
				return {
					machine,
					reason: record.reason,
					probability: record.prediction?.probability ?? null,
					alert: record.prediction?.alert ?? false,
					coverageSeconds: previous[0].coverageSeconds,
					downtimeSeconds: previous[0].states.downtime,
				};
			}),
		),
		pastHours(context, context.machine, 12),
		exactOrigin(context, context.machine),
	]);
	const total = summarize(history);
	const hours: TimedHour[] = history.map(
		({ alarms: _alarms, ...hour }) => hour,
	);
	return {
		at: context.at,
		selected: context.machine,
		origin,
		hours,
		fleet: fleet.sort(
			(a, b) =>
				(b.probability ?? -1) - (a.probability ?? -1) ||
				a.machine.localeCompare(b.machine),
		),
		alarms: total.alarms.slice(0, 10),
		historyFrom: history[0].start,
		historyCoverageSeconds: total.coverage,
		historyUsableSeconds: total.usable,
	};
}
