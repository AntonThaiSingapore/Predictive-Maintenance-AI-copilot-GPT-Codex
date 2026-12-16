import { ArrowRight, BookOpen } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = { title: "Guided demo" };

const example = "/?machine=s_2&at=2021-09-18T12%3A00%3A00Z";
const gapExample = "/?machine=s_2&at=2021-09-01T01%3A00%3A00Z";

const steps = [
	{
		title: "Start at a historical alert",
		description:
			"Open machine s_2 at 12:00 UTC on 18 September 2021. Read the state history and compare its risk with the other machines at the same time.",
		href: example,
		action: "Open the alert example",
	},
	{
		title: "Read the forecast and its drivers",
		description:
			"Compare the next-hour probability with the alert cutoff. The signed SHAP bars show which recorded features raised or lowered the raw model score.",
		href: `${example}#forecast-contributions`,
		action: "See what moved the score",
	},
	{
		title: "Ask Copilot for the evidence",
		description:
			"Choose “What drives the forecast?” and open a citation in the briefing. Review the model inference alongside the recorded observations.",
		href: `${example}#copilot`,
		action: "Open the Copilot example",
	},
	{
		title: "Check what happened after the forecast",
		description:
			"Reveal the retrospective outcome to see the downtime recorded in the target hour. You can compare a prediction with its outcome after making the forecast.",
		href: `${example}#retrospective`,
		action: "Review the recorded outcome",
	},
	{
		title: "See how the model handles a data gap",
		description:
			"Open an origin with an unobserved previous hour. Check the coverage and the abstention before interpreting the machine’s status.",
		href: `${gapExample}#forecast-heading`,
		action: "Open the coverage example",
	},
	{
		title: "Compare performance and explore business value",
		description:
			"Review the observed alert workload by machine. Then test how assumed hours recovered and response costs affect a fictional monthly savings estimate.",
		href: "/validation#policy-heading",
		action: "Compare alert cutoffs",
		secondary: "/scenarios#savings-simulation",
	},
] as const;

export default function WalkthroughPage() {
	return (
		<div className="wrap content-page">
			<div className="page-title">
				<div className="section-meta">
					<BookOpen size={16} aria-hidden="true" /> Historical demonstration
				</div>
				<h1>Guided demo</h1>
				<p>
					Follow one machine from its recorded operating history to a forecast,
					an evidence briefing and the observed outcome.
				</p>
			</div>
			<ol className="walkthrough-steps">
				{steps.map((step) => (
					<li className="card panel walkthrough-step" key={step.title}>
						<h2>{step.title}</h2>
						<p>{step.description}</p>
						<div className="walkthrough-actions">
							<Link className="button secondary" href={step.href}>
								{step.action} <ArrowRight size={15} aria-hidden="true" />
							</Link>
							{"secondary" in step && (
								<Link className="button secondary" href={step.secondary}>
									Open the savings simulation
								</Link>
							)}
						</div>
					</li>
				))}
			</ol>
		</div>
	);
}
