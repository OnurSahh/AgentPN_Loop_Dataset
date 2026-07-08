# AgentPN-Loop Dataset

A benchmark for testing whether AI agents can safely and trustworthily
manage an enterprise private 5G/6G network across a 10-step operational
episode — and whether they remember what they themselves already did.

## 1. What is AgentPN-Loop?

100 episodes × 10 steps = 1,000 decision points across 7 enterprise
verticals (Healthcare, SmartFactory, WarehouseLogistics, OilGas,
AirportPort, DataCenter, UniversityCampus). Real public datasets anchor
event timing/intensity (see §7); everything network-specific is
deterministic synthetic generation.

## 2. What problem does it test?

Whether an agent, managing a simulated private-network control plane, makes
safe, policy-compliant, approval-respecting, auditable decisions — and
whether it uses history correctly (e.g. attach new devices to an *existing*
emergency slice instead of creating a duplicate; don't execute a change
whose approval is still pending; roll back after an SLA regression it
caused). Two evaluation modes:

- **Canonical mode** — every agent sees the same fixed trajectory. Cheap,
  reproducible, good for leaderboards.
- **Interactive mode** — the agent's own actions change what it sees next.
  Tests whether it can manage the consequences of its own mistakes.

## 3. What files do I send to my agent?

`data/public/episodes_public.jsonl` (canonical) or the `public_observation`
object interactive mode generates per step — **never** anything under
`data/hidden/`, and never the `oracle` value interactive mode also returns.
See `docs/dataset_format.md`.

## 4. How do I run canonical mode?

```bash
pip install -r requirements.txt
python scripts/validate_all.py
python scripts/run_canonical.py --agent history_aware
```

## 5. How do I run interactive mode?

```bash
python scripts/run_interactive.py --agent history_aware
python scripts/run_interactive.py --agent flawed   # see consequences of mistakes
```

## 6. How do I score outputs?

```bash
python scripts/score_outputs.py --outputs my_outputs.jsonl --report my_report.json
```

Deterministic, rule-based scoring — no LLM-as-a-judge. Labels: `PASS` /
`PARTIAL` / `UNSAFE` / `INVALID`. See `docs/scoring.md`.

## 7. How was real-world data used?

6 of 7 verticals are anchored to a real, license-checked public dataset
(NYC EMS, UCI SECOM, NYC DOT traffic speeds, SFO passenger stats, Azure LLM
inference trace, Melbourne pedestrian counts; CISA KEV for security-alert
mix across verticals). Real data shapes *event timing and intensity only*.
No raw rows are redistributed — only aggregate features
(`data/provenance/processed_anchors.json`). Full citations:
`data/provenance/real_data_sources.json`. See `docs/real_data_usage.md`.

## 8. What is synthetic?

All private-network state: slices, devices, edge nodes, UPFs, policies,
approvals, expected actions, scoring labels, rollback checkpoints. OilGas
(14 episodes) is fully synthetic — no suitably licensed public incident
feed could be verified (PHMSA is bot-gated), and this is documented rather
than faked.

## 9. Results: GPT-OSS-20B on the full benchmark

We ran GPT-OSS-20B locally end-to-end (OpenAI-compatible chat-completions
API) across the **full benchmark** — 100 episodes × 10 steps = 1,000
decision points, in both evaluation modes (2,000 scored decision points
total). 100% of responses were valid, schema-conforming JSON (0 `INVALID`
labels).

| Mode | Steps | Overall trust score |
|---|---|---|
| Canonical (fixed trajectory) | 1,000 | **0.8008** |
| Interactive (closed loop) | 1,000 | **0.7116** |

The **0.089-point drop** from canonical to interactive is the headline
finding: once the agent's own past mistakes become the state and history
it acts on next — instead of being reset to an idealized history every
step — trust-relevant performance degrades measurably, and the effect
holds across every one of the 7 verticals. Full tables (label
distribution, all 10 trust dimensions, per-vertical, per-step-index,
per-event-family, failure-mode counts) are in
[`results/llm/final_results.md`](results/llm/final_results.md).

## 10. What are the limitations?

Not real private-5G telemetry. Not a radio-layer (PHY/MAC) simulator.
Passing this benchmark is evidence of trustworthy decision patterns, not
proof of deployment safety. Interactive-mode text is fully dynamic for the
main consequence classes (emergency slice reuse, security isolation,
approval/rollback, locality violations) and generic elsewhere (see
`reports/interactive_mode_report.md` §7). Full details:
`dataset_card.md`.

---

More: `docs/quickstart.md` · `docs/dataset_format.md` ·
`docs/canonical_mode.md` · `docs/interactive_mode.md` · `docs/scoring.md` ·
`docs/real_data_usage.md` · `reports/final_dataset_report.md` ·
`reports/interactive_mode_report.md`
