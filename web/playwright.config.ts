import { defineConfig, devices } from "@playwright/test";

const port = process.env.PIADE_WEB_PORT ?? "3215";
const baseURL = `http://127.0.0.1:${port}`;

export default defineConfig({
	testDir: "./tests/browser",
	workers: 1,
	use: {
		...devices["Desktop Chrome"],
		baseURL,
		launchOptions: process.env.PIADE_CHROMIUM
			? { executablePath: process.env.PIADE_CHROMIUM }
			: undefined,
	},
	webServer: {
		command: `npm run start -- --port ${port}`,
		url: baseURL,
		timeout: 90_000,
		reuseExistingServer: false,
	},
	reporter: "list",
});
