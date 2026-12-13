import { BookOpen, Database, Gauge, ShieldCheck } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { pct, shortUtc } from "@/lib/format";
import { manifest } from "@/server/store";

export const metadata: Metadata = { title: "Methodology" };
export const dynamic = "force-dynamic";

export default async function MethodologyPage() {
	const info = await manifest();
	return (
		<div className="wrap content-page">
			<div className="page-title">
				<div className="section-meta">
					<BookOpen size={16} aria-hidden="true" /> Portfolio case study
				</div>
				<h1>How the replay works</h1>
				<p>
					A reproducible workflow from archived packaging-machine intervals to a
					scoped evidence briefing.
				</p>
			</div>
			<div className="method-grid">
				<section className="card panel">
					<Database size={24} className="panel-icon" aria-hidden="true" />
					<h2>Reconstruct the clock</h2>
					<p>
						Clip every recorded interval to UTC hour boundaries. Count the union
						of covered time and retain gaps and overlapping observations
						explicitly.
					</p>
					<p>
						Eligibility uses the preceding hour. The target uses at least{" "}
						{info.targetSeconds / 60} minutes of logged downtime in the
						following hour.
					</p>
				</section>
				<section className="card panel">
					<Gauge size={24} className="panel-icon" aria-hidden="true" />
					<h2>Freeze the forecast</h2>
					<p>
						Expanding training folds selected logistic regression. May–June
						calibrated the score. July–August selected its{" "}
						{pct(info.threshold, 3)} cutoff.
					</p>
					<p>
						Linear SHAP measures contributions on the raw log-odds scale.
						Isolation Forest scores unusual feature combinations separately.
					</p>
					<Link href="/validation">Review measured performance ↗</Link>
				</section>
				<section className="card panel">
					<ShieldCheck size={24} className="panel-icon" aria-hidden="true" />
					<h2>Set the evidence boundary</h2>
					<p>
						Replay forecasts and observed evidence end at the selected origin.
						Events spanning the cutoff display their accrued duration and an
						open end.
					</p>
					<p>
						The Copilot builds a deterministic briefing from bounded read-only
						tools. Revealed outcomes stay in retrospective mode.
					</p>
				</section>
				<section className="card panel">
					<BookOpen size={24} className="panel-icon" aria-hidden="true" />
					<h2>Interpret the limits</h2>
					<p>
						PIADE exposes anonymized machine states and codes. Verified alarm
						meanings, component failures, delivery latency and production output
						across gaps require additional evidence.
					</p>
					<p>
						The historical replay assumes state changes are observable when the
						recorded interval starts.
					</p>
				</section>
			</div>
			<section className="card panel content-card">
				<div className="panel-heading">
					<div>
						<h2>Data and versions</h2>
						<p>Packaging Industry Anomaly DEtection (PIADE)</p>
					</div>
				</div>
				<dl className="method-details">
					<dt>Authors</dt>
					<dd>Tosato, Convento, Masiero, Susto and Beghi, 2022</dd>
					<dt>Available origins</dt>
					<dd>
						{shortUtc(info.firstOrigin)} – {shortUtc(info.lastOrigin)}
					</dd>
					<dt>Data export</dt>
					<dd>
						<code>
							{info.dataVersion} · {info.schema}
						</code>
					</dd>
					<dt>Frozen model</dt>
					<dd>
						<code>{info.modelVersion}</code>
					</dd>
					<dt>Transformation</dt>
					<dd>{info.attribution.transformation}</dd>
				</dl>
				<div className="method-links">
					<a href={info.attribution.version_doi}>PIADE version record ↗</a>
					<a href={info.attribution.mirror}>University of Padua ↗</a>
					<a href={info.attribution.data_license}>CC BY 4.0 data license ↗</a>
					<a href="https://antonthai.dev">Anton Thai’s portfolio ↗</a>
				</div>
			</section>
		</div>
	);
}
