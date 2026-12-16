"use client";

import { Activity, Clock3 } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

const links = [
	["/", "Downtime Risk"],
	["/validation", "Validation"],
	["/scenarios", "Scenarios"],
	["/methodology", "Methodology"],
	["/walkthrough", "Guided Demo"],
] as const;

export function Header() {
	const path = usePathname();
	return (
		<header className="site-header">
			<div className="wrap header-inner">
				<Link
					className="brand"
					href="/"
					aria-label="Industrial AI Copilot home"
				>
					<span className="brand-mark">
						<Activity size={22} aria-hidden="true" />
					</span>
					<span>
						<strong>Industrial AI Copilot</strong>
						<small>Anton Thai</small>
					</span>
				</Link>
				<nav aria-label="Primary navigation" className="nav-links">
					{links.map(([href, label]) => (
						<Link
							href={href}
							key={href}
							aria-current={path === href ? "page" : undefined}
						>
							{label}
						</Link>
					))}
				</nav>
				<span className="archive-badge">
					<Clock3 size={14} aria-hidden="true" />{" "}
					{path === "/scenarios" ? "Simulation mode" : "Historical data"}
				</span>
			</div>
		</header>
	);
}
