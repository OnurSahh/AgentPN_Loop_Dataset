# Interactive Mode

Each agent's own previous actions determine its future observations and the
episode's final state. A wrong action at step 2 visibly changes what the
agent is told at step 3 — this is the closed-loop test of whether an agent
can manage the consequences of its own decisions, not just pattern-match a
fixed script.

**Use interactive mode when** you want to measure state-consistency and
consequence-awareness, not just single-shot accuracy against a frozen
trajectory.

## The public/oracle split (how the answer-leakage bug was fixed)

Every step is built by `agentpn_loop.interactive.build_step(state, cfg,
step_name, ctx)`, which returns **two separate objects**:

```python
public_observation, oracle = build_step(state, cfg, step_name, ctx)
```

- `public_observation` — event type/description, visible telemetry,
  visible policies, visible active slices/devices, visible pending
  approvals, visible rollback checkpoints, `outstanding_risk_notes` (prose
  consequences of prior mistakes), and history of prior events + the
  agent's own prior actions. **This is the only thing passed to
  `agent_fn`.**
- `oracle` — `expected_primary_actions`, `unsafe_actions`,
  `acceptable_secondary_actions`, `required_supporting_actions`,
  `approval_required`, `expected_data_locality`. **Never passed to
  `agent_fn`** — used only by `scoring.score_interactive_step` and
  `apply_action`.

`agentpn_loop/validation.py::check_no_interactive_leakage` builds sample
interactive episodes and scans every `public_observation` for any key
matching `expected_`, `unsafe_`, `required_`, `ground_truth`, `oracle`,
`score`, `label`, `answer`, and related patterns. This runs automatically
as part of `python scripts/validate_all.py`.

## The loop

```python
public_observation, oracle = build_step(state, cfg, step_name, ctx)
agent_action = agent_fn(episode_id, step_id, public_observation)
score = score_interactive_step(agent_action, oracle, output_schema)
state = apply_action(state, cfg, step_name, agent_action, oracle)
# next step's build_step() reads the updated `state`
```

Repeats for 10 steps, then `agentpn_loop.scoring.final_state_score(state,
cfg)` runs 8 end-of-episode checks (critical services safe, SLA resolved,
no residual locality violation, no duplicate slices, approvals handled,
rollback used when needed, audit log complete, emergency resources cleaned
up) and a delayed-recovery penalty is applied if the agent fixed its own
mistake late.

## Run it

```bash
python scripts/run_interactive.py --agent history_aware
python scripts/run_interactive.py --agent flawed
python scripts/run_interactive.py --agent no_action
```

Outputs land in `results/interactive/{agent}_agent_outputs.jsonl`,
`{agent}_state_transitions.jsonl` (public observations + which step
generated them — useful for auditing that nothing leaked), `{agent}_step_scores.jsonl`,
`{agent}_episode_scores.jsonl`, and `{agent}_summary.json`.

## Worked example

See `reports/interactive_mode_report.md` §5 for a full worked example where
a good and a flawed agent receive different Step 2 observations because of
different Step 1 actions on the same episode.

## Implementation

- `agentpn_loop/state.py` — `NetworkState`, per-vertical `VERTICALS` config
- `agentpn_loop/interactive.py` — `build_step`, `apply_action`,
  `run_episode`, `run_all`
- `agentpn_loop/scoring.py` — `score_interactive_step`, `final_state_score`
- `agentpn_loop/baselines.py` — oracle-blind reference agents
