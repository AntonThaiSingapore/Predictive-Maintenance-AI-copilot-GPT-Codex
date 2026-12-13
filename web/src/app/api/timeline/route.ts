import { HOUR_MS, utc } from "@/lib/format";
import { respond } from "@/server/http";
import { boundedInt, replayContext, RequestError } from "@/server/replay";
import { timeline } from "@/server/timeline";

export const dynamic = "force-dynamic";

export async function GET(request: Request) {
	const q = new URL(request.url).searchParams;
	return respond(async () => {
		if (!q.get("at") || !q.get("machine"))
			throw new RequestError("Select a machine and replay origin.");
		const context = await replayContext(q.get("at"), q.get("machine"));
		const hours = boundedInt(q.get("hours"), 1, 1, 24);
		const instant = (value: string | null, fallback: number) => {
			if (value === null) return fallback;
			const ms = Date.parse(value);
			if (!Number.isFinite(ms) || utc(ms) !== value)
				throw new RequestError(
					"Use an exact UTC timestamp for the timeline boundary.",
				);
			return ms;
		};
		return timeline(context, context.machine, {
			from: instant(q.get("from"), context.atMs - hours * HOUR_MS),
			to: instant(q.get("to"), context.atMs),
			cursor: boundedInt(q.get("cursor"), 0, 0, 4999),
			limit: boundedInt(q.get("limit"), 50, 1, 100),
		});
	});
}
