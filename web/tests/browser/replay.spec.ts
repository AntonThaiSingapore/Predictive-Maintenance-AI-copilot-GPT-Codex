import { mkdir } from "node:fs/promises";
import { join } from "node:path";
import { expect, type Page, test } from "@playwright/test";

async function capture(page: Page, name: string) {
	const folder = process.env.PIADE_SCREENSHOT_DIR;
	if (!folder) return;
	await mkdir(folder, { recursive: true });
	await page.evaluate(() => document.fonts.ready);
	await page.screenshot({
		path: join(folder, name),
		animations: "disabled",
		fullPage: false,
	});
}

test("desktop replay, scoped citations, event pages and retrospective reveal", async ({
	page,
}) => {
	const errors: string[] = [];
	page.on("pageerror", (error) => errors.push(error.message));
	await page.setViewportSize({ width: 1440, height: 1040 });
	const response = await page.goto("/");
	expect(await response?.text()).not.toMatch(/PIADE|University of Padua|CC BY|Showcase 02/i);
	await expect(
		page.getByRole("heading", { name: "Machine risk monitoring" }),
	).toBeVisible();
	await expect(page.getByRole("link", { name: "Downtime Risk" })).toHaveAttribute(
		"aria-current",
		"page",
	);
	await expect(
		page.getByRole("button", { name: /s_2.*55\.5%/ }),
	).toHaveAttribute("aria-pressed", "true");
	await expect(page.locator(".retrospective .outcome-box")).toHaveCount(0);
	await capture(page, "gate-c-replay-desktop.png");

	await page.getByRole("button", { name: "What drives the forecast?" }).click();
	const brief = page.getByTestId("copilot-brief");
	await expect(brief).toContainText("55.5% calibrated probability");
	const reference = brief
		.getByRole("link", { name: "Source 1", exact: true })
		.first();
	const target = (await reference.getAttribute("href"))?.slice(1);
	expect(target).toBeTruthy();
	await expect(page.locator(`[id="${target}"]`)).toBeVisible();
	await capture(page, "gate-c-copilot.png");
	await page.getByRole("button", { name: "Load event rows" }).click();
	await expect(
		page.getByRole("table").filter({ hasText: "Observed through" }),
	).toBeVisible();
	await page.getByRole("button", { name: "Reveal next-hour outcome" }).click();
	await expect(page.locator(".retrospective .outcome-box")).toContainText(
		"observed downtime",
	);
	await expect(brief).not.toContainText("Ten-minute burden reached");
	await page.getByRole("button", { name: /s_3.*next-hour risk/ }).click();
	await expect(
		page.getByRole("heading", { name: "s_3 · State history" }),
	).toBeVisible();
	await expect(page.getByTestId("copilot-brief")).toHaveCount(0);
	await expect(page.locator(".retrospective .outcome-box")).toHaveCount(0);
	expect(errors).toEqual([]);
});

test("switching to a gap abstains and a malformed origin shows an error", async ({
	page,
}) => {
	await page.goto("/");
	await page.getByLabel("UTC date").fill("2021-09-01");
	await page.getByLabel("Hour", { exact: true }).selectOption("01");
	await page.getByRole("button", { name: "Apply origin" }).click();
	await expect(
		page.getByRole("heading", { name: "Next-hour forecast" }),
	).toBeVisible();
	await expect(page.getByText("Abstained", { exact: true })).toBeVisible();
	await expect(page.getByText(/machine activity and output in that hour are unknown/i)).toBeVisible();
	await expect(page.locator(".forecast-kpis")).toHaveCount(0);
	await page.goto("/?at=2021-09-18T12%3A15%3A00Z&machine=s_2");
	await expect(
		page.getByRole("heading", { name: "Replay unavailable" }),
	).toBeVisible();
});

test("mobile layout fits viewport and exposes keyboard navigation", async ({
	page,
}) => {
	await page.setViewportSize({ width: 390, height: 844 });
	await page.goto("/");
	await page.keyboard.press("Tab");
	await expect(
		page.getByRole("link", { name: "Skip to content" }),
	).toBeFocused();
	await page.keyboard.press("Enter");
	await expect(page).toHaveURL(/#main-content$/);
	expect(
		await page.evaluate(() => document.documentElement.scrollWidth),
	).toBeLessThanOrEqual(390);
	await page.getByRole("button", { name: "Next UTC hour" }).focus();
	await page.keyboard.press("Enter");
	await expect(page.locator(".origin-stamp time")).toContainText("13:00 UTC");
	await page.goto("/");
	await capture(page, "gate-c-replay-mobile.png");
});

test("validation and methodology load measured assets and provenance", async ({
	page,
}) => {
	await page.goto("/validation");
	await expect(
		page.getByRole("heading", { name: "Model validation" }),
	).toBeVisible();
	await expect(page.getByText("29.09 · above budget")).toBeVisible();
	await expect(page.getByRole("heading", { name: "Machine-specific cutoff experiment" })).toBeVisible();
	await expect(page.getByText("29.09 → 6.58")).toBeVisible();
	const images = page.locator(".metric-figure img");
	await expect(images).toHaveCount(7);
	const widths = await images.evaluateAll(async (items) =>
		Promise.all(
			items.map(async (item) => {
				const image = item as HTMLImageElement;
				image.loading = "eager";
				await image.decode();
				return image.naturalWidth;
			}),
		),
	);
	expect(widths.every((width) => width > 0)).toBeTruthy();
	await capture(page, "gate-c-validation.png");
	await page.getByRole("link", { name: "Methodology", exact: true }).click();
	await expect(
		page.getByRole("heading", { name: "Operational downtime risk forecasting & Industrial AI Copilot" }),
	).toBeVisible();
	await expect(page.getByRole("link", { name: /Dataset provenance/ })).toHaveAttribute(
		"href",
		"https://researchdata.cab.unipd.it/1459/",
	);
	await expect(page.getByText("Feasibility of longer forecasts")).toBeVisible();
});

test("guided examples deep-link to evidence and the savings simulation recomputes", async ({ page }) => {
	await page.goto("/");
	await page.getByRole("link", { name: "Start the guided demo" }).click();
	await expect(page.getByRole("heading", { name: "Guided demo" })).toBeVisible();
	await capture(page, "downtime-guided-demo.png");
	await page.getByRole("link", { name: "Open the Copilot example" }).click();
	await expect(page).toHaveURL(/#copilot$/);
	await expect(page.getByRole("button", { name: "What drives the forecast?" })).toBeVisible();
	await page.getByRole("link", { name: "Guided Demo", exact: true }).click();
	await page.getByRole("link", { name: "Open the savings simulation" }).click();
	const simulation = page.getByRole("region", { name: "Downtime savings simulation" });
	await expect(simulation).toContainText("4 hours");
	await expect(simulation).toContainText("$1,250");
	await capture(page, "downtime-savings-simulation.png");
	const addressable = simulation.getByLabel("Downtime suitable for intervention (%)");
	await addressable.fill("0");
	await expect(simulation).toContainText("0 hours");
	await expect(simulation).toContainText("-$750");
	await addressable.fill("101");
	await expect(addressable).toHaveAttribute("aria-invalid", "true");
	await expect(simulation.getByText("Illustrative net monthly value")).toHaveCount(0);
	await page.setViewportSize({ width: 390, height: 844 });
	expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});

test("synthetic cases stay in their own interface and evidence namespace", async ({
	page,
}) => {
	await page.goto("/scenarios");
	await expect(
		page.getByRole("heading", { name: "Synthetic scenarios" }),
	).toBeVisible();
	await page.getByRole("button", { name: "Missing observations" }).click();
	await expect(
		page.getByRole("heading", { name: "Missing observations" }),
	).toBeVisible();
	await page.getByRole("button", { name: "Summarize this scenario" }).click();
	await expect(page.getByTestId("copilot-brief")).toContainText(
		"39 unobserved minutes",
	);
	await expect(page.locator(".risk-bar")).toHaveCount(0);
	await capture(page, "gate-c-scenarios.png");
});
