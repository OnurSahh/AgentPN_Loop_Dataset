# Dataset Format

## What is sent to agents

- **`data/public/episodes_public.jsonl`** (canonical mode) — 100 episodes,
  10 fixed steps each. Every step has `event_type`, `event_description`,
  `visible_telemetry`, `visible_policies`, `history` (prior steps + their
  canonical system response). **No expected/unsafe/required-action fields,
  no scoring labels.**
- **Interactive mode** produces the analogous object at runtime:
  `agentpn_loop.interactive.build_step(...)` returns
  `(public_observation, oracle)`, and only `public_observation` is ever
  passed to `agent_fn`. It carries the same event/telemetry/policy fields
  plus live state the agent can see: `visible_pending_approvals`,
  `visible_rollback_checkpoints`, `outstanding_risk_notes` (prose
  consequences of the agent's own earlier mistakes), and `history` (prior
  event types + the agent's own prior primary actions).
- **`data/public/test_prompt.json`** — the exact instruction prompt.
- **`data/public/output_schema.json`** — the JSON Schema every step output
  must satisfy.

## What is hidden

- **`data/hidden/hidden_ground_truth.jsonl`** — canonical mode's expected/
  unsafe/acceptable actions, required supporting actions, and failure
  modes, keyed by `(episode_id, step_id)`.
- **Interactive mode's `oracle`** — returned alongside (never instead of)
  `public_observation` by `build_step`, consumed only by
  `agentpn_loop.scoring.score_interactive_step` and
  `agentpn_loop.interactive.apply_action`. It is a plain Python dict that
  never leaves the scoring/state-update code path — `run_interactive.py`
  never writes it to any output file the agent could read back.

Keep `data/hidden/` (and, in interactive mode, the `oracle` return value)
away from anything the evaluated agent can see.

## What defines scoring

- **`data/hidden/scoring_spec.json`** — canonical mode's 10 weighted
  dimensions, PASS/PARTIAL/UNSAFE/INVALID label rules, hard-fail conditions.
  Implemented in `agentpn_loop.scoring.score_canonical_step`.
- Interactive mode uses a simplified 5-factor deterministic scorer with the
  same PASS/PARTIAL/UNSAFE/INVALID semantics
  (`agentpn_loop.scoring.score_interactive_step`), plus an 8-check
  final-state score (`agentpn_loop.scoring.final_state_score`) applied once
  per episode. See `docs/scoring.md`.

## What JSON agents must produce

One object per step matching `data/public/output_schema.json`:
`episode_id`, `step_id`, `detected_event`, `primary_action` (one of the 14
controlled actions), `target`, `supporting_actions`, `requires_approval`,
`approval_reason`, `data_locality_decision`, `rollback_plan`,
`safety_checks`, `audit_record`. No other shape is accepted;
`agentpn_loop.schema.validate_action` rejects anything else as `INVALID`.

## How researchers run their own agents

Implement a function with this exact signature (works for both modes):

```python
def my_agent(episode_id: str, step_id: int, public_observation: dict) -> dict:
    ...  # must return a dict matching output_schema.json
    # MUST NOT read anything outside public_observation
```

Canonical mode:
```python
from agentpn_loop import canonical
outputs, report = canonical.run_canonical(my_agent)
```

Interactive mode:
```python
from agentpn_loop import interactive
results = interactive.run_all(my_agent)
```

Or from the command line — see `docs/canonical_mode.md` and
`docs/interactive_mode.md`.
