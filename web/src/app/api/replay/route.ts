import { respond } from "@/server/http";
import { snapshot } from "@/server/replay";

export const dynamic = "force-dynamic";

export async function GET(request: Request) {
	const query = new URL(request.url).searchParams;
	return respond(() => snapshot(query.get("at"), query.get("machine")));
}
