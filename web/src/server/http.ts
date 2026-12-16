import { RequestError } from "./replay";

export async function respond(
	action: () => Promise<unknown>,
): Promise<Response> {
	const headers = { "Cache-Control": "no-store" };
	try {
		return Response.json(await action(), { headers });
	} catch (error) {
		if (error instanceof RequestError)
			return Response.json(
				{ error: error.message },
				{ status: error.status, headers },
			);
		return Response.json(
			{ error: "Replay data is temporarily unavailable." },
			{ status: 503, headers },
		);
	}
}

export async function boundedJson(
	request: Request | Response,
	maxBytes = 4096,
): Promise<unknown> {
	if (!request.headers.get("content-type")?.includes("application/json"))
		throw new RequestError("Send a JSON request.", 415);
	if (!request.body) throw new RequestError("Request body is missing.");
	if (Number(request.headers.get("content-length")) > maxBytes)
		throw new RequestError("The request is too large.", 413);
	const reader = request.body.getReader();
	const chunks: Uint8Array[] = [];
	let total = 0;
	try {
		for (;;) {
			const next = await reader.read();
			if (next.done) break;
			total += next.value.length;
			if (total > maxBytes) {
				await reader.cancel();
				throw new RequestError("The request is too large.", 413);
			}
			chunks.push(next.value);
		}
	} finally {
		reader.releaseLock();
	}
	try {
		return JSON.parse(Buffer.concat(chunks).toString("utf8"));
	} catch {
		throw new RequestError("The request contains invalid JSON.");
	}
}

// A bounded, process-local guard for the free replay. Paid provider access
// would need a shared limiter and budget before being wired to this handler.
export class RateGate {
	private readonly buckets = new Map<
		string,
		{ until: number; count: number }
	>();
	constructor(
		private readonly limit = 24,
		private readonly windowMs = 60_000,
	) {}

	allow(key: string, now = Date.now()) {
		const previous = this.buckets.get(key);
		if (previous && previous.until > now) {
			previous.count++;
			return previous.count <= this.limit;
		}
		if (this.buckets.size >= 512) {
			for (const [address, entry] of this.buckets)
				if (entry.until <= now) this.buckets.delete(address);
			if (this.buckets.size >= 512 && !previous) return false;
		}
		this.buckets.set(key, { until: now + this.windowMs, count: 1 });
		return true;
	}
}
