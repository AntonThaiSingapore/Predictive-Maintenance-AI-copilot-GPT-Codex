import type { EventFragment, Machine, TimelinePage } from "@/lib/contracts";
import { HOUR_MS, TICKS_PER_SECOND, utc } from "@/lib/format";
import {
	assertScope,
	daysIntersecting,
	type ReplayContext,
	RequestError,
} from "./replay";
import { readEvents } from "./store";

type Options = {
	from: number;
	to: number;
	cursor?: number;
	limit?: number;
	newest?: boolean;
};

export function clipFragments(
	fragments: EventFragment[],
	epochMs: number,
	from: number,
	to: number,
) {
	const startTick = (from - epochMs) * (TICKS_PER_SECOND / 1000);
	const endTick = (to - epochMs) * (TICKS_PER_SECOND / 1000);
	const merged = new Map<string, EventFragment>();
	for (const [id, start, end, state, alarm, activation] of fragments) {
		// Half-open cutoffs exclude rows starting exactly at the origin. A row
		// reaching the cutoff has a visible accrued duration and a hidden end.
		const left = Math.max(start, startTick);
		const right = Math.min(end, endTick);
		if (left >= right) continue;
		const existing = merged.get(id);
		merged.set(id, [
			id,
			Math.min(left, existing?.[1] ?? left),
			Math.max(right, existing?.[2] ?? right),
			state,
			alarm,
			Boolean(existing?.[5] || (activation && start >= startTick)),
		]);
	}
	const toTime = (tick: number) =>
		utc(epochMs + Math.floor(tick / (TICKS_PER_SECOND / 1000)));
	return [...merged.values()]
		.sort((a, b) => a[1] - b[1] || a[0].localeCompare(b[0]))
		.map(([id, start, end, state, code, activation]) => ({
			id,
			state,
			code,
			start: toTime(start),
			end: end === endTick ? null : toTime(end),
			observedThrough: toTime(end),
			seconds: (end - start) / TICKS_PER_SECOND,
			inProgress: end === endTick,
			activation,
		}));
}

export async function timeline(
	context: ReplayContext,
	machine: Machine,
	options: Options,
): Promise<TimelinePage> {
	assertScope(context, machine);
	const { from, to, cursor = 0, limit = 50 } = options;
	if (
		![from, to].every(Number.isSafeInteger) ||
		from >= to ||
		from < context.atMs - 24 * HOUR_MS ||
		to > context.atMs ||
		!Number.isInteger(cursor) ||
		cursor < 0 ||
		cursor >= 5000 ||
		!Number.isInteger(limit) ||
		limit < 1 ||
		limit > 100
	) {
		throw new RequestError(
			"Timeline pages must stay within 24 hours before the selected origin and contain at most 100 rows.",
		);
	}
	const pages = await Promise.all(
		daysIntersecting(from, to).map((day) => readEvents(machine, day)),
	);
	const events = clipFragments(
		pages.flatMap((page) => page ?? []),
		Date.parse(context.version.tickEpoch),
		from,
		to,
	);
	if (options.newest) events.reverse();
	const next = cursor + limit;
	return {
		machine,
		from: utc(from),
		to: utc(to),
		events: events.slice(cursor, next),
		nextCursor: next < Math.min(events.length, 5000) ? next : null,
	};
}
