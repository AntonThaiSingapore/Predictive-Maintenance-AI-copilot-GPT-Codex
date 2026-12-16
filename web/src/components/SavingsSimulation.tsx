"use client";

import { useState } from "react";

const assumptions = [
	{ key: "downtime", label: "Unplanned downtime / month (hours)", initial: 40, max: 744 },
	{ key: "addressable", label: "Downtime suitable for intervention (%)", initial: 25, max: 100 },
	{ key: "recovered", label: "Addressable time recovered (%)", initial: 40, max: 100 },
	{ key: "value", label: "Value per recovered hour (SGD)", initial: 500, max: 1_000_000 },
	{ key: "cost", label: "Response and intervention cost / month (SGD)", initial: 750, max: 1_000_000 },
] as const;
const currency = new Intl.NumberFormat("en-SG", {
	style: "currency",
	currency: "SGD",
	maximumFractionDigits: 0,
});
const hours = new Intl.NumberFormat("en-SG", { maximumFractionDigits: 2 });

export function SavingsSimulation() {
	const [inputs, setInputs] = useState(() =>
		Object.fromEntries(assumptions.map(({ key, initial }) => [key, String(initial)])),
	);
	const values = assumptions.map(({ key, max }) => {
		const raw = inputs[key];
		const value = Number(raw);
		return raw.trim() && Number.isFinite(value) && value >= 0 && value <= max ? value : null;
	});
	const [downtime, addressable, recovered, value, cost] = values;
	const result =
		downtime !== null && addressable !== null && recovered !== null && value !== null && cost !== null
			? {
					saved: downtime * (addressable / 100) * (recovered / 100),
					value,
					cost,
				}
			: null;

	return (
		<section className="card panel content-card" id="savings-simulation" aria-labelledby="savings-heading">
			<div className="panel-heading">
				<div>
					<h2 id="savings-heading">Downtime savings simulation</h2>
					<p>Illustrative monthly scenario · all inputs are assumptions</p>
				</div>
			</div>
			<div className="savings-grid">
				<fieldset className="savings-inputs">
					<legend>Scenario assumptions</legend>
					{assumptions.map(({ key, label, max }, index) => (
						<div className="field" key={key}>
							<label htmlFor={`savings-${key}`}>{label}</label>
							<input
								id={`savings-${key}`}
								type="number"
								inputMode="decimal"
								min={0}
								max={max}
								step="any"
								value={inputs[key]}
								aria-invalid={values[index] === null}
								onChange={(event) => setInputs({ ...inputs, [key]: event.target.value })}
							/>
						</div>
					))}
				</fieldset>
				<div className="savings-results" aria-live="polite">
					{result ? (
						<dl>
							<div>
								<dt>Simulated downtime recovered</dt>
								<dd>{hours.format(result.saved)} hours</dd>
							</div>
							<div>
								<dt>Illustrative gross recovery value</dt>
								<dd>{currency.format(result.saved * result.value)}</dd>
							</div>
							<div>
								<dt>Illustrative net monthly value</dt>
								<dd>{currency.format(result.saved * result.value - result.cost)}</dd>
							</div>
						</dl>
					) : (
						<p>Enter values within the allowed range for all five assumptions.</p>
					)}
					<p className="small-note">
						Recovered time equals monthly downtime × addressable share × recovery
						share. Net value subtracts the assumed monthly response cost. Actual
						savings would require measured intervention outcomes.
					</p>
				</div>
			</div>
		</section>
	);
}
