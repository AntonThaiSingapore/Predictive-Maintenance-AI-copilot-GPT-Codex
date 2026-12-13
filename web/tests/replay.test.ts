import assert from "node:assert/strict";
import test from "node:test";
import { GET as outcomeApi } from "@/app/api/retrospective/route";
import { GET as timelineApi } from "@/app/api/timeline/route";
import type { EventFragment } from "@/lib/contracts";
import { HOUR_MS } from "@/lib/format";
import { replayContext, snapshot } from "@/server/replay";
import { retrospective } from "@/server/retrospective";
import { readAsset } from "@/server/store";
import { clipFragments, timeline } from "@/server/timeline";
import { readOnlyTools } from "@/server/tools";

const at = "2021-09-18T12:00:00Z";
const machine = "s_2";

test("scored and unobserved origins use exactly the selected hour", async () => {
	const known = await snapshot(at, machine);
	assert.equal(known.fleet.length, 5);
	assert.ok(known.origin.prediction);
	assert.equal(known.origin.prediction.probability, 0.5551539853865989);
	assert.ok(
		known.hours.every(
			(hour) => hour.end <= known.at && !Object.hasOwn(hour, "alarmHistory"),
		),
	);
	const gap = await snapshot("2021-09-01T01:00:00Z", machine);
	assert.equal(gap.origin.reason, "unobserved");
	assert.equal(gap.origin.prediction, null);
	assert.equal(gap.hours.at(-1)?.states.downtime, null);
	await assert.rejects(() => snapshot("2021-09-18T12:15:00Z", machine));
	await assert.rejects(() => snapshot("2021-08-31T00:00:00Z", machine));
});

test("through-cutoff duration is invariant to future ends and newly appended records", () => {
	const epoch = Date.parse("2021-09-01T00:00:00Z");
	const tick = 10_000_000;
	const interval: EventFragment = [
		"a",
		3500 * tick,
		3600 * tick,
		"downtime",
		"A_001",
		true,
	];
	const prefix = clipFragments([interval], epoch, epoch, epoch + HOUR_MS);
	const extended: EventFragment = [...interval];
	extended[2] = 3700 * tick;
	const atCutoff: EventFragment = [
		"b",
		3600 * tick,
		3800 * tick,
		"production",
		"A_000",
		false,
	];
	assert.deepEqual(
		clipFragments([extended, atCutoff], epoch, epoch, epoch + HOUR_MS),
		prefix,
	);
	assert.equal(prefix[0].end, null);
	assert.equal(prefix[0].seconds, 100);
	const split: EventFragment[] = [
		["a", 3500 * tick, 3550 * tick, "downtime", "A_001", true],
		["a", 3550 * tick, 3600 * tick, "downtime", "A_001", false],
	];
	assert.deepEqual(clipFragments(split, epoch, epoch, epoch + HOUR_MS), prefix);
});

test("real event pages and forecast tools respect scope and fixed bounds", async () => {
	const scope = await replayContext(at, machine);
	const page = await timeline(scope, machine, {
		from: scope.atMs - HOUR_MS,
		to: scope.atMs,
		limit: 1,
	});
	assert.equal(page.events.length, 1);
	assert.ok(page.nextCursor);
	assert.ok(page.events.every((row) => row.observedThrough <= at));
	await assert.rejects(
		() =>
			timeline(scope, machine, {
				from: scope.atMs - HOUR_MS,
				to: scope.atMs + HOUR_MS,
			}),
		/within 24 hours/,
	);
	await assert.rejects(() =>
		timeline(scope, machine, {
			from: scope.atMs - HOUR_MS,
			to: scope.atMs,
			limit: 101,
		}),
	);
	await assert.rejects(
		() => readOnlyTools(scope).getRiskPrediction("s_3"),
		/outside this replay scope/,
	);
	await assert.rejects(
		() => readOnlyTools(scope).getPredictionExplanation(machine, "other-id"),
		/does not match/,
	);
	assert.equal(await readAsset("../../data/raw/raw_data.csv"), null);
});

test("retrospective outcomes are retrieved only through explicit retrospective mode", async () => {
	const safe = await snapshot(at, machine);
	assert.doesNotMatch(
		JSON.stringify(safe),
		/label_available|downtime_seconds.*target_end|retrospective_outcomes/,
	);
	const response = await retrospective("retrospective", at, machine);
	assert.equal(response.mode, "retrospective");
	assert.equal(response.outcome?.target_end, "2021-09-18T13:00:00Z");
	const rejected = await outcomeApi(
		new Request(
			`http://localhost/api/retrospective?machine=${machine}&at=${at}`,
		),
	);
	assert.equal(rejected.status, 400);
	const future = await timelineApi(
		new Request(
			`http://localhost/api/timeline?machine=${machine}&at=${at}&to=2021-09-18T13:00:00Z`,
		),
	);
	assert.equal(future.status, 400);
});
