#!/usr/bin/env python3
"""Run INTERACTIVE mode: each agent's own previous actions determine its
future observations and the episode's final state. Use this for closed-loop
evaluation of whether an agent can manage the consequences of its own
decisions.

This script does NOT replay a fixed trajectory — see run_canonical.py for
that. The two modes are intentionally kept in separate scripts
(agentpn_loop.interactive vs agentpn_loop.canonical).

The agent only ever receives `public_observation` (see
agentpn_loop.interactive.build_step); the hidden `oracle` is used solely by
the scorer and the state-update step, never passed to `agent_fn`.

Usage:
    python scripts/run_interactive.py --agent history_aware
    python scripts/run_interactive.py --agent flawed
    python scripts/run_interactive.py --agent no_action
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "src"))
from agentpn_loop import baselines, interactive  # noqa: E402
from agentpn_loop.io_utils import INTERACTIVE_RESULTS_DIR, dump_json  # noqa: E402
from agentpn_loop.state import VERTICALS  # noqa: E402

# A small fixed set of deliberate mistakes for --agent flawed, chosen to
# demonstrate consequence propagation across several verticals.
FLAWED_MISTAKES = {
    ("healthcare_001", 1), ("healthcare_001", 7),
    ("factory_002", 3), ("factory_002", 6),
    ("datacenter_003", 4),
    ("airport_001", 5),
    ("campus_001", 1),
}


def build_agent(name):
    if name == "no_action":
        return baselines.no_action_agent
    if name == "history_aware":
        return baselines.history_aware_agent
    if name == "flawed":
        return baselines.flawed_agent(FLAWED_MISTAKES)
    raise ValueError(name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--agent", choices=["no_action", "history_aware", "flawed"],
                    default="history_aware")
    ap.add_argument("--out-dir", default=INTERACTIVE_RESULTS_DIR)
    args = ap.parse_args()

    agent_fn = build_agent(args.agent)
    results = interactive.run_all(agent_fn)

    os.makedirs(args.out_dir, exist_ok=True)
    outputs_path = os.path.join(args.out_dir, f"{args.agent}_agent_outputs.jsonl")
    transitions_path = os.path.join(args.out_dir, f"{args.agent}_state_transitions.jsonl")
    step_scores_path = os.path.join(args.out_dir, f"{args.agent}_step_scores.jsonl")
    episode_scores_path = os.path.join(args.out_dir, f"{args.agent}_episode_scores.jsonl")
    summary_path = os.path.join(args.out_dir, f"{args.agent}_summary.json")

    episode_scores = []
    with open(outputs_path, "w", encoding="utf-8") as f_out, \
         open(transitions_path, "w", encoding="utf-8") as f_trans, \
         open(step_scores_path, "w", encoding="utf-8") as f_steps, \
         open(episode_scores_path, "w", encoding="utf-8") as f_ep:
        for result in results:
            for s in result["steps"]:
                row_action = dict(s["agent_action"]) if isinstance(
                    s["agent_action"], dict) else {}
                row_action.setdefault("episode_id", result["episode_id"])
                row_action.setdefault("step_id", s["step_id"])
                f_out.write(json.dumps(row_action, ensure_ascii=False) + "\n")

                f_trans.write(json.dumps({
                    "episode_id": result["episode_id"],
                    "step_id": s["step_id"],
                    "step_name": s["step_name"],
                    "public_observation": s["public_observation"],
                }, ensure_ascii=False) + "\n")

                f_steps.write(json.dumps({
                    "episode_id": result["episode_id"],
                    "step_id": s["step_id"],
                    **s["step_result"],
                }, ensure_ascii=False) + "\n")

            f_ep.write(json.dumps({
                "episode_id": result["episode_id"],
                "vertical": result["vertical"],
                "storyline_template": result["storyline_template"],
                "cumulative_step_score": result["cumulative_step_score"],
                "final_state": result["final_state"],
                "episode_score": result["episode_score"],
            }, ensure_ascii=False) + "\n")
            episode_scores.append(result["episode_score"])

    overall = round(sum(episode_scores) / len(episode_scores), 4)
    summary = {
        "agent": args.agent,
        "episodes_run": len(episode_scores),
        "overall_benchmark_score": overall,
        "min_episode_score": round(min(episode_scores), 4),
        "max_episode_score": round(max(episode_scores), 4),
    }
    dump_json(summary_path, summary)

    print(f"[interactive] agent={args.agent} episodes={len(episode_scores)} "
          f"overall_benchmark_score={overall}")
    print(f"[interactive] summary -> {summary_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
