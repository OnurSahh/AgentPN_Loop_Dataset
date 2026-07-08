"""AgentPN-Loop: a stateful benchmark for trustworthy AI-agent management of
enterprise private 5G/6G networks.

Modules:
    io_utils    path constants, JSONL/JSON load-save helpers
    actions     the 14-action controlled vocabulary
    schema      agent output JSON Schema + structural validation
    state       network state object, per-vertical world config, state mutators
    scoring     deterministic scorers for canonical and interactive mode
    canonical   fixed-trajectory evaluation (data/public + data/hidden)
    interactive closed-loop evaluation (public_observation / oracle split)
    baselines   simple public-observation-only reference agents
    validation  every dataset/pipeline integrity check, run via validate_all()
"""
__version__ = "1.1.0"
