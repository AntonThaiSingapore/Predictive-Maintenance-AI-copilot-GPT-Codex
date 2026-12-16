import { z } from "zod";
import { MACHINES } from "@/lib/contracts";
import { answerCopilot } from "@/server/copilot";
import { boundedJson, RateGate, respond } from "@/server/http";
import { openRouterOptions } from "@/server/openrouter";
import { RequestError } from "@/server/replay";

export const dynamic = "force-dynamic";

const scope = z.discriminatedUnion("mode", [
	z.strictObject({
		mode: z.literal("historical"),
		at: z.string().max(24),
		machine: z.enum(MACHINES),
		scope: z.enum(["machine", "fleet"]).optional(),
	}),
	z.strictObject({
		mode: z.literal("synthetic"),
		scenario: z.string().max(40),
	}),
]);
const body = z.strictObject({
	selection: scope,
	question: z.string().trim().min(2).max(700),
});
const gate = new RateGate();

export async function POST(request: Request) {
	return respond(async () => {
		const origin = request.headers.get("origin");
		const url = new URL(request.url);
		const host = request.headers.get("host") ?? url.host;
		const forwarded = request.headers.get("x-forwarded-proto");
		const scheme =
			forwarded === "http" || forwarded === "https"
				? `${forwarded}:`
				: url.protocol;
		// Next can normalize a local request URL to localhost while the browser
		// uses 127.0.0.1. Compare with the HTTP authority the client reached.
		if (
			origin &&
			(origin !== `${scheme}//${host}` ||
				request.headers.get("sec-fetch-site") === "cross-site")
		)
			throw new RequestError("Use the replay page to submit questions.", 403);
		// Cap replay requests separately from the optional provider budget.
		const address =
			request.headers.get("x-vercel-forwarded-for")?.slice(0, 100) ?? "local";
		if (!gate.allow(address))
			throw new RequestError(
				"Too many questions. Wait one minute and retry.",
				429,
			);
		const input = body.safeParse(await boundedJson(request));
		if (!input.success)
			throw new RequestError(
				"Choose an allowed replay selection and a short question.",
			);
		const loopback = scheme === "http:" && /^(localhost|127\.0\.0\.1|\[::1\])(?::\d{1,5})?$/.test(host);
		return answerCopilot(
			input.data.selection,
			input.data.question,
			loopback ? openRouterOptions() : undefined,
		);
	});
}
