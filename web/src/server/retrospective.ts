import type { Outcome, OutcomeResponse } from "@/lib/contracts";
import { replayContext, RequestError } from "./replay";
import { readJson } from "./store";

// This is the only reader of the outcomes directory. Replay and Copilot tools
// depend on the predictive store and never import this module.
export async function retrospective(
	mode: string | null,
	at: string | null,
	machineValue: string | null,
): Promise<OutcomeResponse> {
	if (mode !== "retrospective" || !at || !machineValue)
		throw new RequestError("Select an origin in retrospective mode.");
	const context = await replayContext(at, machineValue);
	const entries = await readJson<Record<string, Outcome>>(
		`outcomes/${context.machine}/${context.at.slice(0, 10)}.json.gz`,
	);
	return {
		mode,
		machine: context.machine,
		origin: context.at,
		outcome: entries?.[new Date(context.atMs).getUTCHours()] ?? null,
	};
}
