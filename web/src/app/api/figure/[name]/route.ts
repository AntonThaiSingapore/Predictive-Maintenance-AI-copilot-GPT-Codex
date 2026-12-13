import { FIGURES } from "@/lib/contracts";
import { readFigure } from "@/server/store";

export async function GET(
	_request: Request,
	{ params }: { params: Promise<{ name: string }> },
) {
	const { name } = await params;
	const figure = FIGURES.find((value) => value === name);
	const data = figure ? await readFigure(figure) : null;
	if (!data) return new Response("Figure unavailable", { status: 404 });
	return new Response(new Uint8Array(data), {
		headers: {
			"Content-Type": "image/png",
			"Cache-Control": "public, max-age=3600",
		},
	});
}
