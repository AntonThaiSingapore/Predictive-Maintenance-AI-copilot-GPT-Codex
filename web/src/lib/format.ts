import type { Eligibility, Quality, State } from "./contracts";

export const HOUR_MS = 3_600_000;
export const TICKS_PER_SECOND = 10_000_000;
export const STATE_NAMES: Record<State, string> = {
	production: "Production",
	performance_loss: "Performance loss",
	idle: "Idle",
	scheduled_downtime: "Scheduled downtime",
	downtime: "Unplanned downtime",
};
export const STATUS_NAMES: Record<Eligibility | Quality, string> = {
	eligible: "Qualified",
	qualified: "Qualified",
	partial: "Partial coverage",
	unobserved: "Unobserved",
	overlap: "Conflicting intervals",
	outside_span: "Outside recorded span",
	insufficient_operation: "Low recent operation",
};
export const MODEL_NAMES: Record<string, string> = {
	prevalence: "Training prevalence",
	persistence: "Prior-hour downtime",
	logistic: "Logistic regression",
	xgboost: "XGBoost",
};

export function utc(ms: number) {
	return new Date(ms).toISOString().replace(".000Z", "Z");
}
export function shortUtc(value: string) {
	return `${value.slice(0, 10)} ${value.slice(11, 16)} UTC`;
}
export function pct(value: number | null, digits = 1) {
	return value === null ? "—" : `${(100 * value).toFixed(digits)}%`;
}
export function minText(seconds: number | null) {
	return seconds === null ? "—" : `${(seconds / 60).toFixed(1)} min`;
}
export function count(value: number) {
	return new Intl.NumberFormat("en-SG").format(value);
}

export function featureName(value: string) {
	const names: Record<string, string> = {
		equipment_ID: "Machine identity",
		state_before_origin: "State immediately before forecast",
		max_stop_seconds_1h: "Longest stop in previous hour",
		downtime_seconds_1h: "Previous-hour downtime",
		last_stop_entry_age_seconds: "Time since last observed stop entry",
		observation_age_seconds: "Observation age",
		alarm_starts_1h: "Previous-hour alarm starts",
		distinct_active_alarms_1h: "Distinct alarms in previous hour",
		mean_downtime_seconds_6h: "Average downtime over 6 hours",
		mean_downtime_seconds_24h: "Average downtime over 24 hours",
	};
	return (
		names[value] ??
		value.replaceAll("_", " ").replace(/^./, (letter) => letter.toUpperCase())
	);
}
