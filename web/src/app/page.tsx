import Link from "next/link";
import { ReplayConsole } from "@/components/ReplayConsole";
import { RequestError, snapshot } from "@/server/replay";
import { manifest, replayInfo } from "@/server/store";

export const dynamic = "force-dynamic";

export default async function ReplayPage({
	searchParams,
}: {
	searchParams: Promise<{ at?: string; machine?: string }>;
}) {
	const params = await searchParams;
	try {
		const [data, info] = await Promise.all([
			snapshot(params.at ?? null, params.machine ?? null),
			manifest(),
		]);
		return <ReplayConsole initial={data} info={replayInfo(info)} />;
	} catch (error) {
		return (
			<div className="wrap simple-page">
				<h1>Replay unavailable</h1>
				<p role="alert">
					{error instanceof RequestError
						? error.message
						: "The local replay bundle could not be loaded. The setup guide includes its export command."}
				</p>
				<Link className="button secondary" href="/">
					Open the default replay
				</Link>
			</div>
		);
	}
}
