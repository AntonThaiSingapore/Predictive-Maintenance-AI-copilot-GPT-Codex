import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";
import "@fontsource-variable/inter";
import { Header } from "@/components/Header";
import "./globals.css";

export const metadata: Metadata = {
	title: {
		default: "Machine risk monitoring · Industrial AI Copilot",
		template: "%s · Industrial AI Copilot",
	},
	description:
		"Anton Thai’s case study on operational downtime risk forecasting with a generic production dataset.",
	robots: { index: false, follow: false },
};

export default function Layout({ children }: { children: ReactNode }) {
	return (
		<html lang="en">
			<body>
				<a className="skip-link" href="#main-content">
					Skip to content
				</a>
				<Header />
				<main id="main-content">{children}</main>
				<footer className="site-footer">
					<div className="wrap footer-inner">
						<span>Operational downtime risk forecasting · Anton Thai</span>
						<Link href="/methodology">Data and methodology</Link>
					</div>
				</footer>
			</body>
		</html>
	);
}
