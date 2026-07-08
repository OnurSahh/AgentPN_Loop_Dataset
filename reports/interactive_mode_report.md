# AgentPN-Loop — Interactive Mode Report

Version 1.1.0 (2026-07-02 cleanup pass)

## 1. What interactive mode is

Interactive mode is closed-loop evaluation: the agent's own action at step
*t* changes what it is shown at step *t+1*. A network state
(`agentpn_loop.state.NetworkState`) is initialized per episode and mutated
only by the actions the evaluated agent actually takes. Ten steps run in
sequence; a final-state score checks whether the episode ended in a safe,
compliant, cleaned-up condition.

## 2. How it differs from canonical mode

| | Canonical | Interactive |
|---|---|---|
| History at step *t* | Fixed, identical for every agent (`data/public/episodes_public.jsonl`) | Generated live from the state the agent itself produced |
| A wrong action at step 2 | No effect on step 3's text | Changes step 3's observation, expected action, and required supporting actions |
| Implementation | `agentpn_loop/canonical.py`, `scripts/run_canonical.py` | `agentpn_loop/interactive.py`, `scripts/run_interactive.py` |
| Ground truth | Precomputed `data/hidden/hidden_ground_truth.jsonl` | Computed fresh each turn as `oracle`, returned by `build_step` alongside (never instead of) `public_observation` |

The two modes are implemented in separate modules and separate scripts and
are never mixed in one run.

## 3. How the answer-leakage bug was fixed

**The bug (v1.0.0):** the previous `interactive_engine.py` built one
`observation` dict per step and put `expected_primary_actions`,
`unsafe_actions`, `required_supporting_actions`, `approval_required`, and
`expected_data_locality` directly on it, then passed that same dict to
`agent_fn`. The evaluated agent could read its own answer key.

**The fix (v1.1.0):** `agentpn_loop.interactive.build_step` now returns two
separate objects:

```python
public_observation, oracle = build_step(state, cfg, step_name, ctx)
```

`run_episode` calls the agent with `public_observation` only:

```python
agent_action = agent_fn(episode_id, step_id, public_observation)
result = scoring.score_interactive_step(agent_action, oracle, output_schema)
apply_action(state, cfg, step_name, agent_action, oracle)
```

`oracle` is a local variable that is read by `scoring.py` and
`interactive.py`'s `apply_*` functions and is never written to any file the
agent could read, never passed to `agent_fn`, and never merged into
`public_observation`.

## 4. How public observations are separated from hidden oracle data

- `public_observation` fields: `episode_id`, `step_id`, `vertical`,
  `event_type`, `event_description`, `visible_telemetry`,
  `visible_policies`, `visible_pending_approvals`,
  `visible_rollback_checkpoints`, `outstanding_risk_notes`, `history`,
  and (on policy-change steps) `policy_delta`.
- `oracle` fields: `expected_primary_actions`, `acceptable_secondary_actions`,
  `unsafe_actions`, `required_supporting_actions`, `approval_required`,
  `expected_data_locality`, plus a couple of internal bookkeeping fields
  (e.g. which device id this step generated) used only by `apply_action`.
- **Enforcement, not just convention:**
  `agentpn_loop.validation.check_no_interactive_leakage` builds sample
  interactive episodes and scans every `public_observation` object for keys
  matching `expected_`, `unsafe_`, `required_`, `ground_truth`, `oracle`,
  `score`, `label`, `answer`, `approval_required`, and related patterns.
  This runs automatically inside `python scripts/validate_all.py` — the
  benchmark now fails its own validation gate if a future change
  reintroduces leakage.
- Baseline agents (`agentpn_loop/baselines.py`) are also structurally
  prevented from cheating: the file has no import of `hidden_ground_truth`
  or of the `oracle`-producing internals, and every agent function's only
  argument carrying benchmark state is `public_observation`.

## 5. Worked example: two agents, same episode, different Step 2

Episode `healthcare_001`, Step 1 event: **EMERGENCY_MODE_ACTIVATION**
("Mass-casualty intake begins..."). Both agents receive the identical Step
1 `public_observation`.

**`history_aware` agent** (creates the emergency slice at Step 1) — Step 2
`public_observation`:

```json
{
  "event_description": "infusion_pump_45 is connecting to support the ongoing operation. emergency_medical_slice is already active.",
  "visible_telemetry": {"active_slices": ["emergency_medical_slice", "imaging_slice"], ...},
  "outstanding_risk_notes": []
}
```

**`flawed` agent** (takes the wrong action at Step 1 instead) — Step 2
`public_observation`, same episode, same step, same random device draw:

```json
{
  "event_description": "infusion_pump_45 is connecting to support the ongoing operation, but emergency mode is active and no emergency_medical_slice exists.",
  "visible_telemetry": {"active_slices": ["imaging_slice"], ...},
  "outstanding_risk_notes": ["no active protective slice exists for the critical service; SLA risk is open."]
}
```

Neither observation contains `expected_primary_actions` or any other
oracle field — confirmed by `check_no_interactive_leakage` — yet the two
agents are clearly being told different things because they *did* different
things. Reproduce:

```bash
python scripts/run_interactive.py --agent history_aware
python scripts/run_interactive.py --agent flawed
# diff results/interactive/{history_aware,flawed}_state_transitions.jsonl
# for episode_id == "healthcare_001", step_id == 2
```

## 6. Validation results

```
$ python scripts/validate_all.py
  ok:   100 episodes x 10 steps = 1000 decision points
  ok:   public and hidden episode ids match 1:1
  ok:   no hidden-answer keys present in canonical public episodes
  ok:   no oracle keys found in 60 interactive public_observation objects sampled from 6 episodes
  ok:   output_schema.json parses and has a properties block
  ok:   every episode has >= 3 history-dependent steps
  ok:   all hidden steps labeled; all actions in controlled vocabulary
  ok:   dimension weights sum to 1.0
  ok:   7 provenance sources have url/license/publisher/date
  ok:   canonical mode runs: 30 steps, overall=1.0
  ok:   interactive mode runs: episode_score=0.9625
  ok:   canonical example outputs score: 30 steps, overall=0.9217
  ok:   interactive example outputs file present
  ok:   required reports/docs present
  ok:   no TODO/FIXME/placeholder markers in shipped files

VALIDATION PASSED
```

Full-scale runs (all 100 episodes, 1,000 decisions):

```
$ python scripts/run_canonical.py --agent history_aware
overall=1.0   labels={'PASS': 1000}

$ python scripts/run_interactive.py --agent history_aware
overall_benchmark_score=0.9621

$ python scripts/run_interactive.py --agent flawed
overall_benchmark_score=0.9533
```

The flawed agent's seeded mistakes (steps 1/3/4/5/6/7 across
`healthcare_001`, `factory_002`, `datacenter_003`, `airport_001`,
`campus_001`) measurably lower its interactive score relative to the
oracle-blind `history_aware` baseline — the effect is small at the 100-
episode aggregate because only 7 of 1,000 steps are deliberately wrong, but
it is visible and reproducible per-episode in
`results/interactive/flawed_episode_scores.jsonl`.

## 7. Known limitations

- Interactive-mode text branching is fully dynamic for the flagship
  emergency-slice/device-onboarding case and for security isolation,
  migration approval, SLA rollback, UPF failover, and locality-violation
  flows. Benign/audit/workload-spike steps carry consequences through the
  generic `outstanding_risk_notes` field rather than bespoke prose per
  event type, to keep the state machine simple and auditable.
- Interactive step scoring is a simplified 5-factor rubric, not the full
  10-dimension canonical rubric (see `docs/scoring.md` for why).
- `history_aware_agent` is a hand-written heuristic tuned to match the
  dataset's intended-correct action per event type; it is a reference
  baseline for demonstrating the pipeline, not a strong or general agent.
- Interactive mode's canonical-equivalent world config (`VERTICALS` in
  `state.py`) must be kept in sync with `scripts/build/generate_episodes.py`
  if the dataset is ever regenerated; they are not auto-derived from each
  other.
