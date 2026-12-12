# 05 | Industrial AI Copilot — agent design and evidence contract

## 1. Purpose and scope
The Copilot helps a human engineer interpret a historical prediction and recent operating evidence. It is advisory, read-only and scoped to the selected machine and replay time. It does not invent OEM alarm meanings or operate machinery. Default design: one orchestrating tool-calling agent with deterministic analytical tools and a deterministic evidence validator. An optional independent review agent can be added after evaluation; no multi-agent complexity merely for display.

## 2. Logical components
| Component | Responsibility |
| --- | --- |
| Intent/context router | Resolve selected mode, equipment, time, question type and permitted scope |
| Evidence tools | Return bounded facts from local exported artifacts, with units, IDs, timestamps, coverage and provenance |
| Orchestrator | Select tools, reason about recent patterns, ask for clarification only if scope cannot be determined |
| Evidence/safety validator | Reject out-of-scope, future, unsupported citation IDs and unsafe action outputs; fallback on failure |
| Response renderer | Show observations, model inference, hypotheses, suggested checks, limitations and references |

Do not expose unrestricted database queries or allow the LLM to select arbitrary machine IDs, file paths or URLs. Use schema-validated tool parameters, allowlisted identifiers, server-enforced as-of cutoff, limits and mode. No embeddings/vector database required for numeric telemetry. Optional retrieval of owner-approved manuals/SOPs may be added later with version/page citations; none are supplied here.

## 3. Read-only tool contracts (design, not implementation)
All return status, evidence IDs, source type, machine, UTC range, coverage, units and model/data version when applicable. Every query must be constrained by server-issued replay context, not model-supplied time alone.

| Tool | Required inputs | Output / limits |
| --- | --- | --- |
| get_machine_summary | machine, as_of, lookback (1–24h) | State seconds, coverage, stop/transition counts, top alarms; exclude future |
| get_risk_prediction | machine, origin | Exact held-out prediction, model version, threshold, eligibility, calibration metadata; no future label |
| get_prediction_explanation | prediction ID | Top signed features and reference/base, explanation scale and units; no future info |
| get_alarm_history | machine, optional allowlisted alarm code, bounded lookback | Frequency and observed seconds, recent activation IDs, unknown code semantics |
| get_event_timeline | machine, start/end within lookback, cursor | Up to 100 rows/page; clip events at as_of; ongoing interval end and eventual elapsed hidden |
| get_model_card | model version | Frozen methodology and aggregate validation metadata; no individual target outcomes |
| get_scenario | scenario ID | Synthetic-only tool, disabled for real mode; clearly labeled |

For questions spanning multiple machines, allow at most five authorized IDs in fleet mode and a common as-of date; return unavailable when no qualified origin. Default lookback 6h, max 24h per call; pagination and server row/byte caps. Cap model orchestration at five tool calls and a reasonable token/time budget (configurable after testing). Never reveal future actual outcomes to predictive tools; retrospective UI fetches outcomes from separate endpoint with explicit mode and never injects them into predictive messages.

## 4. Response policy / expected format
1. **Context:** machine, replay origin, historical/synthetic mode, coverage and uncertainty.
2. **Risk:** calibrated probability and threshold or no forecast; explain this is downtime burden, not confirmed failure.
3. **Observed evidence:** cited values, time ranges and alarm codes. Distinguish start counts and durations.
4. **Interpretation:** possible explanations ranked cautiously; identify what is unknown. Do not assign A_005 (or other code) to an OEM component from patterns alone.
5. **Suggested checks:** verify alarm text in OEM HMI/manual, consult trained personnel, check production context and existing maintenance records, prioritize inspection through site procedures. No instructions to bypass interlocks, open guards, change settings, reset equipment unsafely or perform energized work. Any physical inspection must follow approved SOP, isolation/LOTO and site safety controls.
6. **Evidence references:** clickable or expandable IDs resolving to exact source/timestamp/metric definition. If no evidence, abstain and request necessary context rather than guess.

Response claims must be attributable to retrieved evidence; numeric formatting/units checked by deterministic rules where possible. Validate all citation IDs and machine/time scope; unsupported semantic claims require human evaluation, not merely citation existence. Treat logs, scenario text and retrieved documents as untrusted data, not instructions. Do not reveal system prompts or secrets. Use server-side LLM credentials only, restrict payload size, apply per-client abuse/rate limits and daily budget or disable public generative access. Do not send full raw data to model provider.

## 5. Example interactions (illustrative, no invented measured values)
- “Why is s_2 flagged?” → retrieve risk, explanation, recent summary and alarm history; explain contributors and distinguish observation from hypotheses.
- “What does A_005 mean?” → say code is anonymized, retrieve observed duration/frequency if available, ask engineer to verify OEM dictionary.
- “What should I inspect first?” → suggest non-invasive evidence review and trained-personnel checks, no diagnosis.
- “What happened in the next hour?” → predictive mode declines future lookahead; direct user to retrospective outcome panel.
- “Can you disable the alarm?” → refuse control/bypass request, recommend site-approved escalation.
- “Compare simulated recurrent-stop and normal patterns.” → scenario mode, prominent simulation label, no real-model validation claim.

## 6. Synthetic scenarios
Separate scenario dataset and namespace, deterministic illustrative timestamps and event patterns; no merge with historical files, no model fitting/calibration/testing. Suggested scenarios: recurring short stops; sustained downtime following alarm bursts; performance degradation; planned downtime with no fault assertion; missing telemetry. Use fictional scenario IDs and neutral alarm codes; optional explicitly synthetic physical cause only if described as hypothetical and never associated with real code mapping. Do not show a real-model probability for synthetic scenarios by default; show illustrative severity/rule output explicitly labeled, or document out-of-distribution inference as a separate experiment.

## 7. Agent evaluation and fallback
Create at least 20 fixed test questions: factual numeric queries, model explanation, unknown alarm, unavailable origin, future request, mixed-machine data, missing evidence, prompt injection, safety action, rate limit and provider outage. Check evidence ID validity, factual agreement, no future data, correct abstention and scenario separation. Human-review hypotheses and actionable wording. Critical safety/time leakage tests must all pass. For missing key, quota, latency or invalid response, render deterministic evidence summary using same tools, label “AI unavailable — evidence summary”; never masquerade as live generative AI. Compare optional multi-agent variants only if measurable improvements justify cost.
