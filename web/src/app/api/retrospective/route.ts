import { respond } from "@/server/http";
import { retrospective } from "@/server/retrospective";

export const dynamic = "force-dynamic";

export async function GET(request: Request) {
	const query = new URL(request.url).searchParams;
	return respond(() =>
		retrospective(query.get("mode"), query.get("at"), query.get("machine")),
	);
}
