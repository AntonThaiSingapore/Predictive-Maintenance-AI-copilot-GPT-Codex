import type { NextConfig } from "next";

const manifest = "./replay-data/manifest.json";
const snapshots = "./replay-data/snapshots/**/*.json.gz";
const events = "./replay-data/events/**/*.json.gz";
const outcomes = "./replay-data/outcomes/**/*.json.gz";
const figures = "./replay-data/figures/*.png";
const validation = "./replay-data/validation.json";

const config: NextConfig = {
	poweredByHeader: false,
	// Next's CLI bridge opens a child-process channel that is restricted in the
	// workspace sandbox. TypeScript 5.9 can use the in-process checker.
	experimental: { useTypeScriptCli: false },
	// Dynamic reads can cause the static tracer to include the entire directory.
	// Declare route assets and exclude outcomes from every predictive trace.
	outputFileTracingIncludes: {
		"/*": [manifest],
		"/": [snapshots],
		"/api/replay": [snapshots],
		"/api/timeline": [events],
		"/api/copilot": [snapshots, events],
		"/api/retrospective": [outcomes],
		"/api/figure/*": [figures],
		"/validation": [validation],
	},
	outputFileTracingExcludes: {
		"/": [events, outcomes, figures, validation],
		"/api/replay": [events, outcomes, figures, validation],
		"/api/timeline": [snapshots, outcomes, figures, validation],
		"/api/copilot": [outcomes, figures, validation],
		"/api/retrospective": [snapshots, events, figures, validation],
		"/api/figure/*": [snapshots, events, outcomes, validation],
		"/validation": [snapshots, events, outcomes, figures],
		"/methodology": [snapshots, events, outcomes, figures, validation],
		"/scenarios": ["./replay-data/**/*"],
		"/walkthrough": ["./replay-data/**/*"],
		"/_not-found": ["./replay-data/**/*"],
		"/_global-error": ["./replay-data/**/*"],
	},
	async headers() {
		return [
			{
				source: "/:path*",
				headers: [
					{ key: "X-Content-Type-Options", value: "nosniff" },
					{ key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
					{
						key: "Permissions-Policy",
						value: "camera=(), microphone=(), geolocation=()",
					},
					{
						key: "Content-Security-Policy",
						value:
							"base-uri 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self'",
					},
				],
			},
		];
	},
};

export default config;
