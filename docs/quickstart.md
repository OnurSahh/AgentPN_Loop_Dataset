# Quickstart

```bash
pip install -r requirements.txt        # stdlib-only; nothing to install
python scripts/validate_all.py         # confirm the dataset + pipeline are intact
python scripts/run_canonical.py --agent history_aware
python scripts/run_interactive.py --agent history_aware
python scripts/run_interactive.py --agent flawed
python scripts/score_outputs.py --outputs data/examples/canonical_example_outputs.jsonl \
    --report /tmp/my_report.json
```

To evaluate your own agent, write a function
`my_agent(episode_id, step_id, public_observation) -> action_dict` and pass
it to `agentpn_loop.canonical.run_canonical` or
`agentpn_loop.interactive.run_all`. See `docs/dataset_format.md`.
