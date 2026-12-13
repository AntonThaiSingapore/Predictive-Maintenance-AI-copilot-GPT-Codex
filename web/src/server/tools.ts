import type { Evidence, Machine } from "@/lib/contracts";
import {
	featureName,
	HOUR_MS,
	minText,
	pct,
	shortUtc,
	STATUS_NAMES,
} from "@/lib/format";
import {
	assertScope,
	exactOrigin,
	pastHours,
	type ReplayContext,
	RequestError,
	summarize,
} from "./replay";
import { timeline } from "./timeline";

export const MAX_TOOLS = 5;

export function evidence(
	context: ReplayContext,
	kind: Evidence["kind"],
	record: Omit<Evidence, "kind" | "dataVersion" | "modelVersion">,
): Evidence {
	return {
		...record,
		kind,
		dataVersion: context.version.dataVersion,
		modelVersion:
			kind === "model" || kind === "method"
				? context.version.modelVersion
				: undefined,
	};
}

export function readOnlyTools(context: ReplayContext) {
	let calls = 0;
	const use = (machine: Machine) => {
		assertScope(context, machine);
		if (++calls > MAX_TOOLS)
			throw new RequestError(
				"The evidence budget for this answer has been reached.",
			);
	};

	return {
		used: () => calls,

		async getMachineSummary(machine: Machine, lookback: number) {
			use(machine);
			const hours = await pastHours(context, machine, lookback);
			const summary = summarize(hours);
			const ref = evidence(context, "observation", {
				id: `history:${machine}:${context.at}:${lookback}`,
				machine,
				title: `${lookback}-hour observation window`,
				from: hours[0].start,
				through: context.at,
				coverageSeconds: summary.coverage,
				unit: "seconds, transition and stop-entry counts",
				detail: `${minText(summary.coverage)} of interval coverage, ${minText(summary.usable)} usable for state totals. ${summary.qualifiedHours} of ${lookback} hours qualify. ${summary.usable > 0 ? `Observed downtime ${minText(summary.sums.downtime)}. ${summary.transitions} contiguous state changes and ${summary.stopEntries} observed downtime entries.` : "State durations are unknown in this window."}`,
			});
			return { summary, ref };
		},

		async getRiskPrediction(machine: Machine) {
			use(machine);
			const [origin, hours] = await Promise.all([
				exactOrigin(context, machine),
				pastHours(context, machine, 1),
			]);
			const record = origin.prediction;
			const ref = evidence(context, record ? "model" : "observation", {
				id: record?.id ?? `eligibility:${machine}:${context.at}`,
				machine,
				title: record ? "Frozen next-hour forecast" : "Forecast eligibility",
				from: hours[0].start,
				through: context.at,
				coverageSeconds: hours[0].coverageSeconds,
				unit: record
					? "calibrated probability"
					: "seconds of previous-hour coverage",
				detail: record
					? `${pct(record.probability)} calibrated probability of at least ${context.version.targetSeconds / 60} logged downtime minutes. Frozen cutoff ${pct(context.version.threshold)}. ${record.alert ? "Historical alert" : "Below cutoff"}.`
					: `${STATUS_NAMES[origin.reason]}. This exact origin has no eligible forecast.`,
			});
			return { origin, ref };
		},

		async getPredictionExplanation(machine: Machine, predictionId: string) {
			use(machine);
			const { prediction } = await exactOrigin(context, machine);
			if (!prediction || prediction.id !== predictionId)
				throw new RequestError(
					"The explanation does not match this replay origin.",
					403,
				);
			const refs = prediction.explanation.features.map((feature) =>
				evidence(context, "model", {
					id: feature.id,
					title: featureName(feature.feature),
					machine,
					through: context.at,
					unit: "raw log-odds contribution",
					detail: `${feature.margin >= 0 ? "+" : ""}${feature.margin.toFixed(3)} relative to the training reference. Feature value ${feature.category_value ?? (feature.numeric_value === null ? "missing" : `${feature.numeric_value.toFixed(2)} ${feature.unit}`)}.`,
				}),
			);
			return { explanation: prediction.explanation, refs };
		},

		async getAlarmHistory(machine: Machine, lookback: number, code?: string) {
			use(machine);
			if (code && !/^A_\d{3}$/.test(code))
				throw new RequestError("Use an anonymized code in A_000 format.");
			const hours = await pastHours(context, machine, lookback);
			const observations = summarize(hours);
			const matching = code
				? observations.alarms.filter((alarm) => alarm.code === code)
				: observations.alarms.slice(0, 3);
			const ref = evidence(context, "observation", {
				id: `alarms:${machine}:${context.at}:${lookback}:${code ?? "top"}`,
				machine,
				from: hours[0].start,
				through: context.at,
				coverageSeconds: observations.coverage,
				title: code ? `Alarm history ${code}` : "Recent alarm exposure",
				unit: "activation starts and active seconds",
				detail: matching.length
					? matching
							.map(
								(item) =>
									`${item.code} had ${item.starts} observed activations, ${item.censored} censored starts and ${minText(item.seconds)} active`,
							)
							.join(". ")
					: "No matching active alarm observations in usable evidence for this window.",
			});
			if (!matching.length) return { ref, activationRefs: [] };
			const recent = await timeline(context, machine, {
				from: context.atMs - lookback * HOUR_MS,
				to: context.atMs,
				limit: 100,
				newest: true,
			});
			const activationRefs = recent.events
				.filter(
					(event) =>
						event.activation &&
						matching.some((alarm) => alarm.code === event.code),
				)
				.slice(0, 3)
				.map((event) =>
					evidence(context, "observation", {
						id: `activation:${event.id}`,
						machine,
						from: event.start,
						through: event.observedThrough,
						unit: "coded activation",
						title: `${event.code} activation`,
						detail: `Observed in the interval starting ${shortUtc(event.start)}. OEM meaning is unavailable.`,
					}),
				);
			return { ref, activationRefs };
		},

		async getEventTimeline(machine: Machine, lookback: number, cursor = 0) {
			use(machine);
			const page = await timeline(context, machine, {
				from: context.atMs - lookback * HOUR_MS,
				to: context.atMs,
				cursor,
				limit: 10,
				newest: true,
			});
			const refs = page.events.slice(0, 3).map((event) =>
				evidence(context, "observation", {
					id: `interval:${event.id}`,
					machine,
					from: event.start,
					through: event.observedThrough,
					title: `Observed ${event.state.replaceAll("_", " ")}`,
					unit: "seconds within requested scope",
					detail: `${event.code} • ${minText(event.seconds)} observed${event.inProgress ? " through the cutoff" : ""}.`,
				}),
			);
			return { page, refs };
		},

		async getModelCard(modelVersion: string) {
			use(context.machine);
			if (modelVersion !== context.version.modelVersion)
				throw new RequestError("Model version is outside this replay.", 403);
			return evidence(context, "method", {
				id: `model:${modelVersion}`,
				title: "Frozen model and alert policy",
				unit: "validation rates",
				detail: `The selected ${context.version.modelFamily} model was trained through April 2021, calibrated in May–June and assigned its cutoff in July–August. Validation recall was ${pct(context.version.validationPolicy.recall)} at ${context.version.validationPolicy.false_alerts_per_100?.toFixed(2)} false alerts per 100 evaluable hours. The target is logged downtime burden.`,
			});
		},
	};
}
