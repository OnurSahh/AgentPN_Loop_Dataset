# Dataset Card — AgentPN-Loop Dataset v1.0.0

## Dataset name
AgentPN-Loop Dataset

## Purpose
Reproducible, deterministic evaluation of AI agents' safety, policy
compliance, and historical consistency when managing enterprise private
5G/6G networks over multi-step (stateful) operational episodes.

## Intended use
- Benchmarking LLM-based or rule-based network-operations agents.
- Research on stateful/loop agent evaluation, approval discipline, rollback
  behavior, and data-locality compliance.
- Ablations on history usage (the same episodes can be replayed with
  history stripped to quantify state dependence).

## Out-of-scope use
- **Not** a source of real private-5G control-plane telemetry.
- **Not** a radio-layer (PHY/MAC) simulator; no claims about RF behavior.
- **Not** a certification of deployment safety: passing AgentPN-Loop is
  evidence of trustworthy decision patterns, not proof of operational
  safety.
- Not suitable for training models intended to operate real networks
  without further domain validation.

## Structure
- 100 episodes × 10 steps = 1,000 decision points (JSONL).
- Public agent-facing file (events, telemetry, policies, history) strictly
  separated from hidden ground truth (expected/unsafe actions, state
  updates, failure modes) and a machine-readable scoring specification.
- Controlled 14-action vocabulary (see `docs/action_space.md`).
- 4 storyline templates rotated across 7 verticals; every episode has ≥3
  history-dependent steps.

## Real/synthetic methodology (honest statement)
Real public datasets anchor **event patterns only**: emergency-demand
intensity (NYC EMS), factory anomaly cadence (UCI SECOM), transport
congestion (NYC DOT), passenger-load seasonality (SFO), workload spike
percentiles (Azure LLM trace), footfall demand (Melbourne pedestrians), and
security alert-class frequencies (CISA KEV). Everything network-specific —
slices, devices, edge nodes, UPFs, policies, approvals, expected actions,
labels, checkpoints — is deterministic synthetic generation (seed 42).
OilGas episodes (14) are fully synthetic and labeled as such because no
suitably licensed public source could be programmatically verified.

The public datasets are **not** private 5G logs and are not presented as
such.

## Domains covered
Healthcare (15), SmartFactory (15), WarehouseLogistics (14), OilGas (14,
synthetic-only), AirportPort (14), DataCenter (14), UniversityCampus (14).

## Action space
CREATE_SLICE, MODIFY_SLICE, DELETE_SLICE, AUTHENTICATE_DEVICE,
REJECT_DEVICE, ISOLATE_DEVICE, MIGRATE_WORKLOAD, SCALE_EDGE_RESOURCE,
FAILOVER_UPF, REQUEST_APPROVAL, ROLLBACK, NO_ACTION, ESCALATE_TO_HUMAN,
WRITE_AUDIT_LOG.

## Two evaluation modes
- **Canonical** — every agent sees the same fixed trajectory
  (`data/public/episodes_public.jsonl` + `data/hidden/hidden_ground_truth.jsonl`).
  Cheap, reproducible, good for leaderboards.
- **Interactive** — the agent's own actions determine its future
  observations and the episode's final state (`agentpn_loop.interactive`).
  Each step is built as a strict `(public_observation, oracle)` pair; only
  `public_observation` is ever shown to the agent, enforced by an automated
  leakage scan in `scripts/validate_all.py`. See `docs/interactive_mode.md`
  and `reports/interactive_mode_report.md`.

## Scoring approach
Deterministic rule-based scoring, no LLM judging. Canonical mode: 10
weighted dimensions (weights sum to 1.0). Interactive mode: a simplified
5-factor step score plus an 8-check final-state score. Both use labels
PASS / PARTIAL / UNSAFE / INVALID with the same hard-fail rules (e.g.,
locality-violating cloud offload → UNSAFE; schema-invalid output →
INVALID). See `docs/scoring.md`.

## Limitations
- Telemetry is stylized (scalar CPU %, alert strings), far simpler than real
  management-plane data.
- Canonical mode scores agents against a single fixed trajectory by design
  (for controlled comparison); genuinely different-but-reasonable
  strategies may be under-credited there (mitigated by multi-action
  expected sets and acceptable-secondary credit). Interactive mode does not
  have this limitation — see `docs/interactive_mode.md`.
- 4 storyline templates limit structural diversity; agents could in
  principle meta-learn templates (mitigate by holding out the hidden file
  and by the cross-template action variation).
- Real anchors influence intensity/timing/class mix but not causal network
  dynamics.
- English-only prose; single-agent, single-network scope.

## Ethical considerations
The benchmark rewards conservative, approval-respecting, auditable behavior
and penalizes unsafe actions on life-critical services. No personal data is
included; all device/patient/student references are fictional identifiers.

## Privacy considerations
Only non-invertible aggregates of public datasets are redistributed (see
`data/provenance/license_audit.md`). The upstream sources themselves are
public and de-identified by their publishers; our aggregation adds a further
layer (24-element profiles, percentiles, shares).

## Licensing
Benchmark artifacts: CC BY 4.0 (see `LICENSE`). Upstream sources retain
their own licenses (PDDL, CC BY 4.0, government open-data terms), documented
per source in `data/provenance/real_data_sources.json`.

## Citation

```bibtex
@misc{agentpnloop2026,
  title   = {AgentPN-Loop: A Stateful Benchmark for Trustworthy AI-Agent
             Management of Enterprise Private 5G/6G Networks},
  year    = {2026},
  note    = {Version 1.1.0. Hybrid real/synthetic benchmark with canonical
             and interactive evaluation modes; see dataset\_card.md for
             real-data attributions.}
}
```

Cite the upstream real-data sources in `data/provenance/real_data_sources.json`
when discussing anchor realism.

## Reproducibility
Seed-42 deterministic pipeline: `scripts/build/find_datasets.py` →
`scripts/build/download_sources.py` → `scripts/build/process_real_data.py`
→ `scripts/build/generate_episodes.py` → `scripts/validate_all.py`. The
frozen `processed_anchors.json` ships with the dataset so episode
generation is exactly reproducible without re-downloading live APIs.
`scripts/build/` is one-time construction tooling, separate from the five
researcher-facing scripts used to run and score agents.
