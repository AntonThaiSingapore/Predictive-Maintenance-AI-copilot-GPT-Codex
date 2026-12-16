import { FlaskConical } from "lucide-react";
import type { Metadata } from "next";
import { SavingsSimulation } from "@/components/SavingsSimulation";
import { ScenarioBrowser } from "@/components/ScenarioBrowser";

export const metadata: Metadata = { title: "Synthetic scenarios" };

export default function ScenariosPage() {
	return (
		<div className="wrap content-page scenario-page">
			<div className="page-title">
				<div className="section-meta">
					<FlaskConical size={16} aria-hidden="true" /> Simulation only
				</div>
				<h1>Synthetic scenarios</h1>
				<p>
					Explore fictional operating patterns and practice reasoning from the
					available evidence.
				</p>
			</div>
			<ScenarioBrowser />
			<SavingsSimulation />
		</div>
	);
}
