import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";
import "@fontsource-variable/inter";
import { Header } from "@/components/Header";
import "./globals.css";

export const metadata: Metadata = {
	title: {
		default: "Fleet replay · Industrial AI Copilot",
		template: "%s · Industrial AI Copilot",
	},
	description:
		"Anton Thai’s industrial analytics case study using held-out PIADE packaging-machine logs.",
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
						<span>Showcase 02 · Anton Thai</span>
						<Link href="/methodology">Data, methods and attribution</Link>
					</div>
				</footer>
			</body>
		</html>
	);
}
