"use client";

import { ArrowUp, BookOpen, MessageSquare, ShieldCheck } from "lucide-react";
import { type FormEvent, useId, useRef, useState } from "react";
import type { Brief, CopilotSelection } from "@/lib/contracts";
import { shortUtc } from "@/lib/format";

const historicalPrompts = [
	"What drives the forecast?",
	"Summarize the last 6 hours",
	"What does A_005 mean?",
];
const syntheticPrompts = [
	"Summarize this scenario",
	"What should I review in this example?",
];

function Answer({ brief }: { brief: Brief }) {
	const prefix = useId().replaceAll(":", "");
	const refs = new Map(brief.evidence.map((ref, index) => [ref.id, index + 1]));
	return (
		<div className="brief" data-testid="copilot-brief">
			{brief.sections.map((section) => (
				<div key={section.label} className="brief-section">
					<strong>{section.label}</strong>
					{section.claims.map((claim) => (
						<p key={claim.text}>
							{claim.text}
							{claim.citations.map((id) => (
								<a
									className="citation"
									href={`#${prefix}-source-${refs.get(id)}`}
									key={id}
									aria-label={`Source ${refs.get(id)}`}
								>
									{refs.get(id)}
								</a>
							))}
						</p>
					))}
				</div>
			))}
			{brief.evidence.length > 0 && (
				<div className="reference-list">
					<div className="reference-title">
						<BookOpen size={14} aria-hidden="true" /> Evidence references
					</div>
					{brief.evidence.map((ref, index) => (
						<details key={ref.id} id={`${prefix}-source-${index + 1}`}>
							<summary>
								{index + 1}. {ref.title}
							</summary>
							<p>{ref.detail}</p>
							<small>
								{ref.machine ? `${ref.machine} · ` : ""}
								{ref.through ? `${shortUtc(ref.through)} · ` : ""}
								{ref.dataVersion}
							</small>
							<code>{ref.id}</code>
						</details>
					))}
				</div>
			)}
		</div>
	);
}

export function CopilotPanel({ selection }: { selection: CopilotSelection }) {
	const [question, setQuestion] = useState("");
	const [fleet, setFleet] = useState(false);
	const [turns, setTurns] = useState<
		{ id: number; question: string; brief: Brief }[]
	>([]);
	const sequence = useRef(0);
	const [error, setError] = useState("");
	const [busy, setBusy] = useState(false);
	const isSynthetic = selection.mode === "synthetic";
	const prompts = isSynthetic ? syntheticPrompts : historicalPrompts;
	const engine = turns.at(-1)?.brief.engine;

	async function ask(text: string) {
		const clean = text.trim();
		if (busy || clean.length < 2) return;
		setBusy(true);
		setError("");
		const scoped =
			selection.mode === "historical"
				? { ...selection, scope: fleet ? "fleet" : "machine" }
				: selection;
		try {
			const response = await fetch("/api/copilot", {
				method: "POST",
				headers: { "Content-Type": "application/json" },
				body: JSON.stringify({ selection: scoped, question: clean }),
			});
			const result = await response.json();
			if (!response.ok) throw new Error(result.error);
			// The server receives one question and the current scope. Prior chat turns
			// stay in this local component and never widen the evidence request.
			const id = ++sequence.current;
			setTurns((previous) => [
				...previous.slice(-3),
				{ id, question: clean, brief: result as Brief },
			]);
			setQuestion("");
		} catch (failure) {
			setError(
				failure instanceof Error
					? failure.message
					: "The evidence briefing is unavailable.",
			);
		} finally {
			setBusy(false);
		}
	}

	function submit(event: FormEvent<HTMLFormElement>) {
		event.preventDefault();
		void ask(question);
	}

	return (
		<section className="card copilot-panel" id="copilot" aria-label="Industrial AI Copilot">
			<div className="copilot-head">
				<span className="copilot-icon">
					<MessageSquare size={20} aria-hidden="true" />
				</span>
				<div>
					<h2>Copilot</h2>
					<p>
						{selection.mode === "historical"
							? `${selection.machine} · ${shortUtc(selection.at)}`
							: "Selected fictional scenario"}
					</p>
				</div>
			</div>
			<div className="copilot-body">
				<div className="engine-label">
					<ShieldCheck size={15} aria-hidden="true" />{" "}
					{engine === "validated-provider-plan"
						? "OpenRouter-assisted evidence"
						: engine === "deterministic"
							? "Deterministic evidence summary"
							: "Read-only evidence tools"}
				</div>
				<p className="copilot-intro">
					{isSynthetic
						? "Ask about this fictional operating pattern."
						: "Ask about the forecast, recent operating history or an anonymized alarm code."}
				</p>
				<div className="prompt-list">
					{prompts.map((prompt) => (
						<button
							className="prompt-chip"
							type="button"
							disabled={busy}
							onClick={() => void ask(prompt)}
							key={prompt}
						>
							{prompt}
						</button>
					))}
				</div>
				{selection.mode === "historical" && (
					<label className="fleet-toggle">
						<input
							type="checkbox"
							checked={fleet}
							onChange={(event) => {
								setFleet(event.target.checked);
								setTurns([]);
							}}
							disabled={busy}
						/>{" "}
						Fleet scope
					</label>
				)}
				<div className="chat-log" aria-live="polite" aria-busy={busy}>
					{turns.map((turn) => (
						<div key={turn.id} className="chat-turn">
							<div className="question-bubble">{turn.question}</div>
							<Answer brief={turn.brief} />
						</div>
					))}
					{busy && (
						<p className="small-note" role="status">
							Checking scoped evidence…
						</p>
					)}
					{error && (
						<p className="feedback error" role="alert">
							{error}
						</p>
					)}
				</div>
				<form className="question-form" onSubmit={submit}>
					<label
						className="sr-only"
						htmlFor={`copilot-question-${isSynthetic ? "sim" : "real"}`}
					>
						Ask Copilot
					</label>
					<textarea
						id={`copilot-question-${isSynthetic ? "sim" : "real"}`}
						maxLength={700}
						rows={2}
						placeholder="Ask about the evidence…"
						value={question}
						onChange={(event) => setQuestion(event.target.value)}
					/>
					<button
						type="submit"
						className="button primary send-button"
						aria-label="Send question"
						disabled={question.trim().length < 2 || busy}
					>
						<ArrowUp size={19} aria-hidden="true" />
					</button>
				</form>
			</div>
		</section>
	);
}
