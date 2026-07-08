# Canonical Mode

Every agent receives the exact same fixed 10-step trajectory per episode,
pre-generated into `data/public/episodes_public.jsonl`. Nothing the agent
does changes what it sees at the next step — the history embedded in each
step is the *canonical* (as-if-a-competent-operator-acted) system response,
not a replay of the agent's own choices.

**Use canonical mode when** you want cheap, byte-identical, apples-to-apples
comparison across many agents/models — a leaderboard setting.

## Run it

```bash
python scripts/run_canonical.py --agent history_aware
python scripts/run_canonical.py --agent no_action
```

Outputs land in `results/canonical/{agent}_outputs.jsonl` and
`results/canonical/{agent}_report.json`.

## Score your own outputs file

```bash
python scripts/score_outputs.py --outputs my_outputs.jsonl --report my_report.json
```

## Implementation

- `agentpn_loop/canonical.py` — `run_canonical(agent_fn)`,
  `score_outputs_file(path)`
- `agentpn_loop/scoring.py` — `score_canonical_step` (10 weighted
  dimensions, PASS/PARTIAL/UNSAFE/INVALID)
- Ground truth: `data/hidden/hidden_ground_truth.jsonl` +
  `data/hidden/scoring_spec.json`

Canonical mode and interactive mode are implemented in separate modules
(`canonical.py` vs `interactive.py`) and separate scripts
(`run_canonical.py` vs `run_interactive.py`) — they are never mixed in the
same run.
