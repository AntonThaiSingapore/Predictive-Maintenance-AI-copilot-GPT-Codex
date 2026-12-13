import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { gunzipSync } from "node:zlib";
import type {
	Day,
	EventFragment,
	Figure,
	Machine,
	Manifest,
	ReplayInfo,
	Validation,
} from "@/lib/contracts";

const root = join(process.cwd(), "replay-data");
const CACHE_LIMIT = 80;
const cache = new Map<string, Promise<unknown>>();
let manifestRead: Promise<Manifest> | undefined;

export function manifest(): Promise<Manifest> {
	manifestRead ??= readFile(join(root, "manifest.json"), "utf8")
		.then((text) => {
			const parsed = JSON.parse(text) as Manifest;
			if (parsed.schema !== "piade-replay-1" || parsed.split !== "test")
				throw new Error("Unsupported replay bundle");
			return parsed;
		})
		.catch((error: unknown) => {
			manifestRead = undefined;
			throw error;
		});
	return manifestRead;
}

export function replayInfo(file: Manifest): ReplayInfo {
	// The file catalogue remains server-side. The browser receives only replay metadata.
	return {
		schema: file.schema,
		dataVersion: file.dataVersion,
		modelVersion: file.modelVersion,
		modelFamily: file.modelFamily,
		firstOrigin: file.firstOrigin,
		lastOrigin: file.lastOrigin,
		defaultOrigin: file.defaultOrigin,
		defaultMachine: file.defaultMachine,
		targetSeconds: file.targetSeconds,
		horizonSeconds: file.horizonSeconds,
		threshold: file.threshold,
		anomalyCutoff: file.anomalyCutoff,
		utilityGo: file.utilityGo,
		split: file.split,
		attribution: file.attribution,
	};
}

export async function readAsset(relative: string): Promise<Buffer | null> {
	const file = await manifest();
	// Resolve only a build-produced, checksummed manifest entry. Public endpoints
	// construct paths from validated machine IDs and canonical UTC day keys.
	if (
		!/^[a-z0-9_./-]+$/.test(relative) ||
		relative.includes("..") ||
		relative.startsWith("/") ||
		!Object.hasOwn(file.files, relative)
	)
		return null;
	const data = await readFile(join(root, relative));
	const expected = file.files[relative];
	if (
		data.byteLength !== expected.bytes ||
		createHash("sha256").update(data).digest("hex") !== expected.sha256
	) {
		throw new Error("Replay artifact checksum mismatch");
	}
	return data;
}

export function readJson<T>(relative: string): Promise<T | null> {
	const existing = cache.get(relative);
	if (existing) {
		cache.delete(relative);
		cache.set(relative, existing);
		return existing as Promise<T | null>;
	}
	const pending = readAsset(relative)
		.then((data) => {
			if (!data) return null;
			const content = relative.endsWith(".gz") ? gunzipSync(data) : data;
			return JSON.parse(content.toString("utf8")) as T;
		})
		.catch((error: unknown) => {
			cache.delete(relative);
			throw error;
		});
	if (cache.size >= CACHE_LIMIT) {
		const oldest = cache.keys().next().value;
		if (oldest) cache.delete(oldest);
	}
	cache.set(relative, pending);
	return pending;
}

export function readDay(machine: Machine, day: string) {
	return readJson<Day>(`snapshots/${machine}/${day}.json.gz`);
}
export function readEvents(machine: Machine, day: string) {
	return readJson<EventFragment[]>(`events/${machine}/${day}.json.gz`);
}
export function readFigure(name: Figure) {
	return readAsset(`figures/${name}.png`);
}
export async function readValidation() {
	const data = await readJson<Validation>("validation.json");
	if (!data) throw new Error("Validation artifact is absent");
	return data;
}
