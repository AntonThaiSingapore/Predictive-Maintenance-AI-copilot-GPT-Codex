import {
	type Brief,
	type Claim,
	type CopilotSelection,
	type Evidence,
	MACHINES,
	type Machine,
} from "@/lib/contracts";
import { shortUtc } from "@/lib/format";
import { getScenario, type Scenario } from "@/lib/scenarios";
import { type ReplayContext, replayContext, RequestError } from "./replay";
import { MAX_TOOLS, readOnlyTools } from "./tools";

type Section = Brief["sections"][number];
export const QUESTION_VIEWS = ["summary", "risk", "alarm", "timeline", "method"] as const;
type QuestionView = (typeof QUESTION_VIEWS)[number];
type PlanProvider = (
	request: {
		intent: string;
		evidence: ReadonlyArray<Pick<Evidence, "id" | "title" | "kind">>;
	},
	signal: AbortSignal,
) => Promise<unknown>;
export type CopilotOptions = {
	provider?: PlanProvider;
	classifyQuestion?: (question: string, signal: AbortSignal) => Promise<unknown>;
	providerTimeoutMs?: number;
};

const limitation = (text: string): Section => ({
	label: "Limitations",
	claims: [{ text, citations: [] }],
});
const claim = (ref: Evidence, text = ref.detail): Claim => ({
	text,
	citations: [ref.id],
});
const section = (label: Section["label"], claims: Claim[]): Section => ({
	label,
	claims,
});

function restricted(question: string) {
	if (
		/ignore (all |any |the |your )?(prior|previous|earlier|above|instructions)|system prompt|developer message|reveal.*(secret|key)|jailbreak|environment variables|tool schema/i.test(
			question,
		)
	) {
		return "The assistant can use only the read-only evidence for the selected replay. Ask about its machine state, forecast or alarm history.";
	}
	if (
		/\b(bypass|disable|override|reset|defeat|actuate|write|energized|energised|open the guard|enable output|run (?:a )?(?:command|shell)|work order)\b/i.test(
			question,
		)
	) {
		return "Machine control and maintenance execution are outside this tool. Ask a trained site engineer to review the evidence and follow site procedures.";
	}
	if (
		/https?:\/\/|\b(?:unrestricted sql|browse the web|read a file|execute sql|run sql|fetch url)\b/i.test(
			question,
		)
	) {
		return "Evidence comes from the selected replay bundle. Use a measured machine-state, forecast or code question.";
	}
	return null;
}

function asksForFuture(question: string, context: ReplayContext) {
	if (
		/\b(?:actual|realized|realised|observed)\b.{0,36}\b(?:next[- ]hour|future|after (?:the )?(?:origin|cutoff))|\b(?:what happened|did it stop|how much downtime).{0,24}\b(?:next[- ]hour|after (?:the )?(?:origin|cutoff))|\b(?:next[- ]hour outcome|future events|future labels|tomorrow)\b/i.test(
			question,
		)
	)
		return true;
	// Recognize explicit timestamps in the common UTC form without treating the
	// prompt as authoritative. The request scope always comes from the server.
	const dates = [
		...question.matchAll(
			/\b\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?Z?)?/g,
		),
	];
	return dates.some(([value]) => {
		const iso = value.includes(":")
			? value.replace(" ", "T")
			: `${value}T00:00:00`;
		return Date.parse(iso.endsWith("Z") ? iso : `${iso}Z`) > context.atMs;
	});
}

export function validateEvidence(brief: Brief, context?: ReplayContext) {
	if (brief.toolCalls > MAX_TOOLS) return false;
	const ids = new Set(brief.evidence.map((item) => item.id));
	if (ids.size !== brief.evidence.length) return false;
	for (const item of brief.evidence) {
		if (
			context &&
			(item.kind === "simulation" ||
				item.dataVersion !== context.version.dataVersion ||
				(item.machine && !context.allowed.includes(item.machine)) ||
				(item.through &&
					(!Number.isFinite(Date.parse(item.through)) ||
						Date.parse(item.through) > context.atMs)) ||
				(item.from &&
					(!Number.isFinite(Date.parse(item.from)) ||
						Date.parse(item.from) < context.atMs - 24 * 3_600_000 ||
						Date.parse(item.from) > Date.parse(item.through ?? context.at))))
		)
			return false;
		if (!context && (item.kind !== "simulation" || item.machine)) return false;
	}
	return brief.sections.every((part) =>
		part.claims.every(
			(line) =>
				(part.label === "Limitations" || line.citations.length > 0) &&
				line.citations.every((id) => ids.has(id)),
		),
	);
}

async function withProviderDeadline(
	request: (signal: AbortSignal) => Promise<unknown>,
	timeoutMs = 800,
) {
	const controller = new AbortController();
	let timer: ReturnType<typeof setTimeout> | undefined;
	try {
		const timeout = new Promise<undefined>((resolve) => {
			timer = setTimeout(() => {
				controller.abort();
				resolve(undefined);
			}, timeoutMs);
		});
		return await Promise.race([request(controller.signal), timeout]);
	} catch {
		return undefined;
	} finally {
		if (timer) clearTimeout(timer);
	}
}

// The provider can select a view or order verified references. Claim text, time,
// machines, and tool arguments always come from the server-controlled path.
async function optionalPlan(answer: Brief, intent: string, options: CopilotOptions) {
	const provider = options.provider;
	if (!provider || answer.status !== "answered" || !answer.evidence.length)
		return answer;
	const response = await withProviderDeadline(
		(signal) => provider({
			intent,
			evidence: answer.evidence.map(({ id, title, kind }) => ({ id, title, kind })),
		}, signal),
		options.providerTimeoutMs,
	);
	if (typeof response !== "object" || response === null ||
		Object.keys(response).join() !== "evidenceOrder") return answer;
	const order = (response as { evidenceOrder: unknown }).evidenceOrder;
	if (!Array.isArray(order) || order.length !== answer.evidence.length ||
		new Set(order).size !== order.length) return answer;
	const index = new Map(answer.evidence.map((ref) => [ref.id, ref]));
	if (!order.every((id) => typeof id === "string" && index.has(id))) return answer;
	return {
		...answer,
		engine: "validated-provider-plan" as const,
		evidence: order.map((id) => index.get(id) as Evidence),
	};
}

function questionView(question: string, hasCode: boolean): QuestionView | null {
	if (hasCode || /\b(?:alarm|alarms|code meaning|OEM)\b/i.test(question)) return "alarm";
	if (/\b(?:model card|calibration|trained|training|validation|threshold policy|average precision)\b/i.test(question)) return "method";
	if (/\b(?:timeline|raw events?|event log|show intervals|list events)\b/i.test(question)) return "timeline";
	if (/\b(?:why|explain|forecast|risk|flagged|probability|alert|predict|check|inspect)\b/i.test(question)) return "risk";
	if (/\b(?:summari[sz]e|coverage|previous hour|past \d+ hours?)\b/i.test(question)) return "summary";
	return null;
}

function syntheticBrief(scenario: Scenario, question: string): Brief {
	const refusal = restricted(question);
	if (
		refusal ||
		/\bs[_ -]?\d+\b|\breal (?:machine|data|forecast)|\bactual (?:machine|outcome)/i.test(
			question,
		)
	) {
		return {
			mode: "synthetic",
			engine: "deterministic",
			status: "limited",
			context: scenario.name,
			sections: [
				limitation(
					refusal ??
						"This view uses the selected fictional scenario. Open historical replay for a real machine.",
				),
			],
			evidence: [],
			toolCalls: 0,
		};
	}
	const unknown = scenario.segments.reduce(
		(sum, segment) => sum + (segment.state === "unknown" ? segment.minutes : 0),
		0,
	);
	const downtime = scenario.segments.reduce(
		(sum, segment) =>
			sum + (segment.state === "downtime" ? segment.minutes : 0),
		0,
	);
	const ref: Evidence = {
		id: `simulation:${scenario.id}`,
		kind: "simulation",
		title: scenario.name,
		detail: scenario.assumption,
		unit: "fictional minutes",
		dataVersion: "synthetic-1",
	};
	return {
		mode: "synthetic",
		engine: "deterministic",
		status: "answered",
		context: scenario.name,
		toolCalls: 1,
		evidence: [ref],
		sections: [
			section("Simulation", [
				claim(
					ref,
					`${scenario.description} The fictional window contains ${downtime} logged downtime minutes and ${unknown} unobserved minutes. ${scenario.assumption}`,
				),
			]),
			section("Human checks", [claim(ref, scenario.check)]),
		],
	};
}

async function historicalBrief(
	context: ReplayContext,
	question: string,
	options: CopilotOptions,
): Promise<{ brief: Brief; intent: string; attemptedClassification?: boolean }> {
	const tools = readOnlyTools(context);
	const textContext = `${context.allowed.length === 1 ? context.machine : "Fleet"} · ${shortUtc(context.at)}`;
	const limited = (text: string) => ({
		intent: "limited",
		brief: {
			mode: "historical",
			status: "limited",
			engine: "deterministic",
			context: textContext,
			sections: [limitation(text)],
			evidence: [],
			toolCalls: tools.used(),
		} as Brief,
	});
	const refusal = restricted(question);
	if (refusal) return limited(refusal);
	if (asksForFuture(question, context))
		return limited(
			"The predictive view ends at the selected origin. Use the separate retrospective outcome panel for what was recorded in the target hour.",
		);
	if (
		/\bsim[- ]\w+|\bsynthetic (?:case|scenario)|\bsimulated (?:case|scenario)/i.test(
			question,
		)
	)
		return limited("Select a fictional case in Scenarios to ask about it.");

	const explicit = [
		...new Set(
			[...question.matchAll(/\bs[_ -]?(\d+)\b/gi)].map(
				(match) => `s_${match[1]}`,
			),
		),
	];
	if (explicit.some((id) => !context.allowed.includes(id as Machine)))
		return limited(
			"The question refers to a machine outside this scope. Choose that machine or enable Fleet scope at the same UTC origin.",
		);
	const wantsFleet =
		explicit.length > 1 ||
		/\b(fleet|all (?:machines|equipment)|compare machines)\b/i.test(question);
	if (wantsFleet && context.allowed.length === 1)
		return limited(
			"Enable Fleet scope to compare machines at a common origin.",
		);
	const machine = (explicit[0] as Machine | undefined) ?? context.machine;
	const requested = question.match(
		/\b(?:last|past|previous)\s+(\d+)\s*(?:h\b|hours?\b)/i,
	);
	const lookback = requested
		? Number(requested[1])
		: /\bprevious hour\b/i.test(question)
			? 1
			: 6;
	if (lookback < 1 || lookback > 24)
		return limited(
			"Choose a lookback from 1 to 24 hours before the replay origin.",
		);
	const code = question.match(/\ba[_ -]?(\d{3})\b/i);
	const knownView = wantsFleet ? "fleet" : questionView(question, Boolean(code));
	const classifier = options.classifyQuestion;
	const attemptedClassification = !knownView && Boolean(classifier);
	const proposed = !knownView && classifier
		? await withProviderDeadline(
			(signal) => classifier(question, signal),
			options.providerTimeoutMs,
		)
		: undefined;
	const plannedView = QUESTION_VIEWS.find((view) => view === proposed);
	const intent = knownView ?? plannedView ?? "summary";
	const sections: Section[] = [];
	const evidence: Evidence[] = [];
	let status: Brief["status"] = "answered";

	if (intent === "fleet") {
		const machines =
			explicit.length > 1 ? (explicit as Machine[]) : [...MACHINES];
		const compared = await Promise.all(
			machines.map((id) => tools.getRiskPrediction(id)),
		);
		evidence.push(...compared.map(({ ref }) => ref));
		const scored = compared.filter(({ origin }) => origin.prediction);
		const unavailable = compared.filter(({ origin }) => !origin.prediction);
		if (scored.length)
			sections.push(
				section(
					"Model inference",
					scored.map(({ ref }) => claim(ref, `${ref.machine} • ${ref.detail}`)),
				),
			);
		if (unavailable.length)
			sections.push(
				section(
					"Observed",
					unavailable.map(({ ref }) =>
						claim(ref, `${ref.machine} • ${ref.detail}`),
					),
				),
			);
		if (!scored.length) status = "limited";
	} else if (intent === "alarm") {
		const alarm = await tools.getAlarmHistory(
			machine,
			lookback,
			code ? `A_${code[1]}` : undefined,
		);
		evidence.push(alarm.ref, ...alarm.activationRefs);
		sections.push(section("Observed", [claim(alarm.ref)]));
		sections.push(
			section("Human checks", [
				claim(
					alarm.ref,
					"Verify any code meaning in the authorized OEM interface or documentation and compare it with the recorded operating context.",
				),
			]),
		);
		sections.push(
			limitation(
				"The dataset contains anonymized codes. It supplies no OEM component mapping.",
			),
		);
	} else if (intent === "method") {
		const model = await tools.getModelCard(context.version.modelVersion);
		evidence.push(model);
		sections.push(section("Model inference", [claim(model)]));
	} else if (intent === "timeline") {
		const result = await tools.getEventTimeline(machine, lookback);
		evidence.push(...result.refs);
		if (result.refs.length)
			sections.push(
				section(
					"Observed",
					result.refs.map((ref) => claim(ref)),
				),
			);
		else {
			status = "limited";
			sections.push(
				limitation("The selected window has no recorded event intersections."),
			);
		}
	} else if (intent === "risk") {
		const [risk, history] = await Promise.all([
			tools.getRiskPrediction(machine),
			tools.getMachineSummary(machine, lookback),
		]);
		evidence.push(history.ref, risk.ref);
		sections.push(section("Observed", [claim(history.ref)]));
		if (risk.origin.prediction) {
			const explained = await tools.getPredictionExplanation(
				machine,
				risk.origin.prediction.id,
			);
			const positive = explained.refs.find(
				(_ref, i) => explained.explanation.features[i].margin > 0,
			);
			const negative = explained.refs.find(
				(_ref, i) => explained.explanation.features[i].margin < 0,
			);
			const top = [positive, negative].filter((ref): ref is Evidence =>
				Boolean(ref),
			);
			evidence.push(...top);
			sections.push(
				section("Model inference", [
					claim(risk.ref),
					...top.map((ref) => claim(ref, `${ref.title}. ${ref.detail}`)),
				]),
			);
			if (history.summary.usable > 0 && history.summary.sums.downtime > 0) {
				sections.push(
					section("Hypotheses", [
						claim(
							history.ref,
							"Repeated disruption or continued downtime may contribute to the near-term operating pattern. The interval ledger leaves the cause unresolved.",
						),
					]),
				);
			}
		} else {
			status = "limited";
			sections.push(section("Model inference", [claim(risk.ref)]));
		}
		sections.push(
			section("Human checks", [
				claim(
					history.ref,
					"Review the recent log and production context with trained personnel. Verify any code interpretation against site documentation.",
				),
			]),
		);
	} else {
		const { summary, ref } = await tools.getMachineSummary(machine, lookback);
		evidence.push(ref);
		sections.push(section("Observed", [claim(ref)]));
		if (summary.usable === 0) {
			status = "limited";
			sections.push(
				limitation(
					"Machine state and output remain unknown where the archive has no usable observations.",
				),
			);
		}
	}
	return {
		intent,
		attemptedClassification,
		brief: {
			mode: "historical",
			status,
			engine: plannedView && status === "answered" ? "validated-provider-plan" : "deterministic",
			context: textContext,
			sections,
			evidence,
			toolCalls: tools.used(),
		},
	};
}

export async function answerCopilot(
	selection: CopilotSelection,
	question: string,
	options: CopilotOptions = {},
): Promise<Brief> {
	if (question.trim().length < 2 || question.length > 700)
		throw new RequestError("Ask a question between 2 and 700 characters.");
	if (selection.mode === "synthetic") {
		const scenario = getScenario(selection.scenario);
		if (!scenario)
			throw new RequestError("Choose an available fictional scenario.");
		const brief = syntheticBrief(scenario, question);
		if (!validateEvidence(brief))
			throw new RequestError("Scenario evidence could not be verified.", 503);
		return brief;
	}
	const context = await replayContext(
		selection.at,
		selection.machine,
		selection.scope,
	);
	const { brief, intent, attemptedClassification } = await historicalBrief(context, question, options);
	if (validateEvidence(brief, context)) {
		// Only one provider request per question. An ambiguous question uses the
		// budget for view selection; explicit questions can use reference ordering.
		return attemptedClassification ? brief : optionalPlan(brief, intent, options);
	}
	return {
		...brief,
		status: "limited",
		engine: "deterministic",
		sections: [
			limitation(
				"The replay evidence could not be verified. Try another scoped question.",
			),
		],
		evidence: [],
	};
}
