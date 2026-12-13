import type { State } from "./contracts";

export type Scenario = {
	id: string;
	name: string;
	description: string;
	assumption: string;
	check: string;
	segments: { state: State | "unknown"; minutes: number; code?: string }[];
};

// Fictional minutes and codes stay in this namespace. No real replay IDs,
// model probabilities or target labels are attached to these records.
export const SCENARIOS: readonly Scenario[] = [
	{
		id: "sim-recurrence",
		name: "Recurring short stops",
		description: "Short interruptions repeat during an otherwise active hour.",
		assumption:
			"A fictional activity log is complete. Every stop segment represents the same neutral simulation code.",
		check:
			"Compare stop spacing with the fictional production schedule and available operator notes.",
		segments: [
			{ state: "production", minutes: 17 },
			{ state: "downtime", minutes: 2, code: "SIM-01" },
			{ state: "production", minutes: 16 },
			{ state: "downtime", minutes: 2, code: "SIM-01" },
			{ state: "production", minutes: 12 },
			{ state: "downtime", minutes: 3, code: "SIM-01" },
			{ state: "production", minutes: 8 },
		],
	},
	{
		id: "sim-sustained",
		name: "Long stop after a burst",
		description: "A series of short coded events precedes a sustained stop.",
		assumption:
			"The event order is illustrative. The code carries no diagnostic meaning.",
		check:
			"Review which simulated observations precede the stop and which occur during it.",
		segments: [
			{ state: "production", minutes: 19 },
			{ state: "downtime", minutes: 2, code: "SIM-02" },
			{ state: "production", minutes: 5 },
			{ state: "downtime", minutes: 3, code: "SIM-02" },
			{ state: "performance_loss", minutes: 3 },
			{ state: "downtime", minutes: 28, code: "SIM-02" },
		],
	},
	{
		id: "sim-degradation",
		name: "Performance degradation",
		description: "Increasing time is spent in a reduced-performance state.",
		assumption:
			"Performance loss is a simulated state. No counts, speed telemetry or verified cause are supplied.",
		check:
			"Review the fictional process context for changes before treating the pattern as a maintenance issue.",
		segments: [
			{ state: "production", minutes: 20 },
			{ state: "performance_loss", minutes: 6 },
			{ state: "production", minutes: 10 },
			{ state: "performance_loss", minutes: 24 },
		],
	},
	{
		id: "sim-scheduled",
		name: "Scheduled stop",
		description: "A planned interruption falls in the middle of the hour.",
		assumption:
			"The schedule is part of the fictional context and the stop has no alarm code.",
		check:
			"Verify the declared planned activity before classifying the interruption.",
		segments: [
			{ state: "production", minutes: 16 },
			{ state: "scheduled_downtime", minutes: 32 },
			{ state: "production", minutes: 12 },
		],
	},
	{
		id: "sim-missing",
		name: "Missing observations",
		description: "The middle of the timeline has an explicit observation gap.",
		assumption: "Machine state and output are unknown in the gap.",
		check:
			"Look for an independent fictional log that covers the missing period.",
		segments: [
			{ state: "production", minutes: 11 },
			{ state: "unknown", minutes: 39 },
			{ state: "idle", minutes: 10 },
		],
	},
];

export function getScenario(id: string) {
	return SCENARIOS.find((item) => item.id === id);
}
