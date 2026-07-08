# AgentPN-Loop Dataset — Final Construction Report

Build date: 2026-07-02 · Version 1.0.0 · Generator seed 42

> **Note (v1.1.0 restructuring):** the dataset content described below
> (100 episodes, 1,000 steps, 6 real-anchored verticals) is unchanged. The
> scripts referenced here (`validate_dataset.py`, `validate_schema.py`,
> `score_agent_outputs.py`) were consolidated into `scripts/validate_all.py`
> and `scripts/score_outputs.py` as part of the v1.1.0 cleanup and
> interactive-mode answer-leakage fix — see `cleanup_report.md` and
> `reports/interactive_mode_report.md`. Limitation #2 below (no closed-loop
> consequences) is now addressed by interactive mode
> (`docs/interactive_mode.md`); canonical mode is kept as-is for controlled
> comparison.

## Scale
- **Episodes:** 100 (validated exactly)
- **Steps:** 10 per episode, 1,000 total decision points (validated exactly)
- **History-dependent steps:** 549 of 1,000 (every episode has 5–6; minimum requirement was 3)
- **Domains:** 7 verticals — Healthcare 15, SmartFactory 15, WarehouseLogistics 14, OilGas 14, AirportPort 14, DataCenter 14, UniversityCampus 14
- **Storyline templates:** 4 (emergency_lifecycle, approval_rollback, security_campaign, policy_locality), rotated per vertical
- **Event families:** all 10 required families covered (device authorization, critical-service protection, privacy/data locality, edge overload, mobility/continuity, governance/approval/rollback/audit, security anomaly, SLA degradation, network-function failure, policy change under active service)

## Real datasets used (7)
| Source | Publisher | License | Role |
|---|---|---|---|
| EMS Incident Dispatch Data | FDNY / NYC Open Data | NYC Open Data terms | Healthcare demand intensity + severity mix |
| SECOM | UCI ML Repository | CC BY 4.0 | Smart-factory anomaly cadence |
| DOT Traffic Speeds NBE | NYC DOT / NYC Open Data | NYC Open Data terms | Warehouse-logistics congestion levels |
| Air Traffic Passenger Statistics | SFO / DataSF | PDDL | Airport surge seasonality |
| Azure LLM Inference Trace 2023 | Microsoft (AzurePublicDataset) | CC BY 4.0 | Data-center workload spike percentiles |
| Pedestrian Counting System | City of Melbourne | CC BY 4.0 | Campus footfall demand |
| Known Exploited Vulnerabilities Catalog | CISA | US Gov public feed | Security alert-class mix (cross-vertical) |

6 of 7 verticals are real-data-anchored (86 of 100 episodes); the target minimum was 4 domains.

## Excluded datasets and why
- **PHMSA pipeline incidents** — full download returns HTTP 403 (bot-gated); could not be retrieved or verified in-pipeline → OilGas is synthetic-only, explicitly labeled.
- **DOE OE-417** — endpoint timeouts.
- **NEMSIS** — requires a manual data-request process.
- **SWaT/WADI** — signed-request access; redistribution restrictions.
- **CICIDS, CRAWDAD, Alibaba/Google traces** — registration walls or multi-GB downloads unnecessary given lighter authoritative anchors; Kaggle mirrors rejected for provenance ambiguity.

Full log: `data/provenance/dataset_search_log.md`.

## Redistribution
- **Raw data redistributed: NO.** Raw files live outside the dataset folder and the ZIP.
- **Shipped:** only non-invertible aggregate features (`data/provenance/processed_anchors.json`) — normalized profiles, percentiles, distribution shares. Audit: `data/provenance/license_audit.md`.

## Validation results (all passing, re-verified at v1.1.0)
- `python scripts/validate_all.py` → **PASSED** (counts, canonical + interactive leakage scans, action-vocabulary closure, weights sum to 1.0, provenance completeness, canonical/interactive mode smoke runs, example outputs score successfully, reports present, zero placeholder/TODO markers)
- `python scripts/score_outputs.py --outputs data/examples/canonical_example_outputs.jsonl --report ...` → deterministic report; example run: overall 0.9217, labels {PASS: 27, PARTIAL: 1, UNSAFE: 1, INVALID: 1} — three non-PASS labels are deliberately injected mistakes demonstrating the full label space.

## Scoring-script status
Working and deterministic. 10 weighted dimensions (weights sum to 1.0), labels PASS/PARTIAL/UNSAFE/INVALID, hard-fail rules (unsafe action, locality-violating cloud offload, schema-invalid output). No LLM-as-a-judge, no semantic similarity. Reports per-episode, per-vertical, per-event-family, per-dimension scores and failure-mode counts.

## Known limitations
1. Telemetry is stylized (scalar CPU %, alert strings) — far simpler than real management-plane data.
2. ~~Canonical-environment convention: agent mistakes do not propagate into later inputs~~ — addressed by interactive mode as of v1.1.0; canonical mode retains this property intentionally, for controlled comparison.
3. Four storyline templates bound structural diversity.
4. Real anchors shape event timing/intensity/class mix, not causal network dynamics; no radio-layer simulation is claimed.
5. OilGas vertical (14 episodes) is fully synthetic.
6. English-only, single-agent, single-network scope.

## Deliverable
`AgentPN_Loop_Dataset_Clean.zip` — complete dataset folder (public data, hidden ground truth, scoring spec, schemas, prompt, provenance, examples, `src/agentpn_loop` package, 5 researcher-facing scripts + `scripts/build/` generation tooling, 6 docs, 2 reports, README, dataset card, LICENSE).
