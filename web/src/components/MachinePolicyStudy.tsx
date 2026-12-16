import review from "@/lib/downtime-review.json";
import { count, pct } from "@/lib/format";

export function MachinePolicyStudy() {
	const { machines, fleet_test: fleet } = review.alert_policy;
	return (
		<section className="card panel content-card" aria-labelledby="policy-heading">
			<div className="panel-heading">
				<div>
					<h2 id="policy-heading">Machine-specific cutoff experiment</h2>
					<p>July–August policy selection · September–January test comparison</p>
				</div>
				<span className="status muted">Exploratory policy</span>
			</div>
			<div className="table-scroll">
				<table>
					<thead>
						<tr>
							<th scope="col">Machine</th>
							<th scope="col">Validation positives / hours</th>
							<th scope="col">Candidate cutoff</th>
							<th scope="col">Test recall · shared → candidate</th>
							<th scope="col">Test false alerts / 100 · shared → candidate</th>
						</tr>
					</thead>
					<tbody>
						{machines.map(({ machine, candidate_cutoff, supported, validation, test }) => (
							<tr key={machine}>
								<th scope="row">{machine}</th>
								<td>{count(validation.shared.positives)} / {count(validation.shared.n)}</td>
								<td>{pct(candidate_cutoff)}{supported ? "" : " · shared"}</td>
								<td>{pct(test.shared.recall)} → {pct(test.candidate.recall)}</td>
								<td>
									{test.shared.false_alerts_per_100.toFixed(2)} →{" "}
									{test.candidate.false_alerts_per_100.toFixed(2)}
								</td>
							</tr>
						))}
						<tr className="highlight-row">
							<th scope="row" colSpan={3}>Fleet</th>
							<td>{pct(fleet.shared.recall)} → {pct(fleet.candidate.recall)}</td>
							<td>
								{fleet.shared.false_alerts_per_100.toFixed(2)} →{" "}
								{fleet.candidate.false_alerts_per_100.toFixed(2)}
							</td>
						</tr>
					</tbody>
				</table>
			</div>
			<p className="small-note">
				Candidates maximize validation recall under ten false alerts per 100
				evaluable hours per machine. Machines with limited validation support
				use the shared cutoff. The monitoring page serves the original frozen
				alert policy.
			</p>
		</section>
	);
}
