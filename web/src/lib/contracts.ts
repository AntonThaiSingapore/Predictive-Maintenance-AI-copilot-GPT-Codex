export const MACHINES = ["s_1", "s_2", "s_3", "s_4", "s_5"] as const;
export const STATES = [
	"production",
	"performance_loss",
	"idle",
	"scheduled_downtime",
	"downtime",
] as const;
export const FIGURES = [
	"ranking",
	"calibration",
	"threshold_policy",
	"confusion",
	"test_strata",
	"importance",
	"anomaly",
] as const;
export type Machine = (typeof MACHINES)[number];
export type State = (typeof STATES)[number];
export type Figure = (typeof FIGURES)[number];
export type Quality =
	"qualified" | "partial" | "unobserved" | "overlap" | "outside_span";
export type Eligibility = Quality | "eligible" | "insufficient_operation";

export type Attribution = {
	dataset: string;
	version_doi: string;
	mirror: string;
	data_license: string;
	transformation: string;
};

export interface ReplayInfo {
	schema: "piade-replay-1";
	dataVersion: string;
	modelVersion: string;
	modelFamily: string;
	firstOrigin: string;
	lastOrigin: string;
	defaultOrigin: string;
	defaultMachine: Machine;
	targetSeconds: number;
	horizonSeconds: number;
	threshold: number | null;
	anomalyCutoff: number;
	utilityGo: boolean;
	split: "test";
	attribution: Attribution;
}

export type Metric = {
	n: number;
	positives: number;
	average_precision: number | null;
	roc_auc: number | null;
	brier: number | null;
	log_loss: number | null;
	precision: number | null;
	recall: number | null;
	false_alerts_per_100: number | null;
	alert_rate: number | null;
	tp: number;
	fp: number;
	tn: number;
	fn: number;
};

export interface Manifest extends ReplayInfo {
	tickEpoch: string;
	originCount: number;
	predictionCount: number;
	eventCount: number;
	payloadBytes: number;
	validationPolicy: Metric;
	files: Record<string, { bytes: number; sha256: string }>;
}

export type AlarmHour = {
	code: string;
	starts: number;
	censored: number;
	seconds: number;
	downtime_seconds: number;
};

export interface Hour {
	quality: Quality;
	coverageSeconds: number;
	states: Record<State, number | null>;
	transitions: number | null;
	stopEntries: number | null;
	maxStopSeconds: number | null;
	alarms: AlarmHour[];
}

export interface FeatureEffect {
	id: string;
	feature: string;
	unit: string;
	numeric_value: number | null;
	category_value: string | null;
	margin: number;
}

export interface Forecast {
	id: string;
	probability: number;
	alert: boolean;
	anomaly: { score: number; flagged: boolean };
	explanation: {
		baseMargin: number;
		rawMargin: number;
		otherMargin: number;
		features: FeatureEffect[];
	};
}

export interface Origin {
	eligible: boolean;
	reason: Eligibility;
	evidenceAt: string | null;
	ageSeconds: number | null;
	stateBefore: State | null;
	prediction: Forecast | null;
}

export type Day = {
	hours: Record<string, Hour>;
	origins: Record<string, Origin>;
};
export type EventFragment = [
	id: string,
	startTick: number,
	endTick: number,
	state: State,
	alarm: string,
	activationHere: boolean,
];
export type TimedHour = Omit<Hour, "alarms"> & { start: string; end: string };
export type AlarmTotal = {
	code: string;
	starts: number;
	censored: number;
	seconds: number;
	downtimeSeconds: number;
};

export type FleetRow = {
	machine: Machine;
	reason: Eligibility;
	probability: number | null;
	alert: boolean;
	coverageSeconds: number;
	downtimeSeconds: number | null;
};

export type ReplaySnapshot = {
	at: string;
	selected: Machine;
	fleet: FleetRow[];
	origin: Origin;
	hours: TimedHour[];
	alarms: AlarmTotal[];
	historyFrom: string;
	historyCoverageSeconds: number;
	historyUsableSeconds: number;
};

export type TimelineEvent = {
	id: string;
	state: State;
	code: string;
	start: string;
	end: string | null;
	observedThrough: string;
	seconds: number;
	inProgress: boolean;
	activation: boolean;
};

export type TimelinePage = {
	machine: Machine;
	from: string;
	to: string;
	events: TimelineEvent[];
	nextCursor: number | null;
};
export type Outcome = {
	target_end: string;
	available: boolean;
	label: 0 | 1 | null;
	downtime_seconds: number | null;
	quality: string;
	coverage_seconds: number;
};
export type OutcomeResponse = {
	mode: "retrospective";
	machine: Machine;
	origin: string;
	outcome: Outcome | null;
};

export type Validation = {
	test: Record<string, Metric>;
	coverage: {
		scope: string;
		origins: number;
		past_eligible: number;
		abstentions: number;
		evaluable: number;
		positives: number;
		unknown_target: number;
	}[];
	utility: { go: boolean; checks: Record<string, boolean> };
	slices: (Metric & { model: string; scope: string; group: string })[];
	intervals: {
		scope: string;
		model: string;
		metric: string;
		lower_95: number | null;
		upper_95: number | null;
	}[];
	transfer: (Metric & { machine: Machine; family: string })[];
	anomaly: {
		scope: string;
		group: string;
		eligible: number;
		flagged: number;
		flag_rate: number;
		flagged_known_targets: number;
		positive_and_flagged: number;
	}[];
	calibration: {
		model: string;
		scale: string;
		n: number;
		lower: number;
		upper: number;
		mean_score: number;
		observed_rate: number;
	}[];
};

export type ReplaySelection = {
	at: string;
	machine: Machine;
	scope?: "machine" | "fleet";
};
export type CopilotSelection =
	| ({ mode: "historical" } & ReplaySelection)
	| { mode: "synthetic"; scenario: string };
export type EvidenceKind = "observation" | "model" | "method" | "simulation";
export type Evidence = {
	id: string;
	kind: EvidenceKind;
	title: string;
	detail: string;
	machine?: Machine;
	from?: string;
	through?: string;
	coverageSeconds?: number;
	unit: string;
	dataVersion: string;
	modelVersion?: string;
};
export type Claim = { text: string; citations: string[] };
export type Brief = {
	mode: "historical" | "synthetic";
	status: "answered" | "limited";
	engine: "deterministic" | "validated-provider-plan";
	context: string;
	sections: {
		label:
			| "Observed"
			| "Model inference"
			| "Hypotheses"
			| "Human checks"
			| "Limitations"
			| "Simulation";
		claims: Claim[];
	}[];
	evidence: Evidence[];
	toolCalls: number;
};
