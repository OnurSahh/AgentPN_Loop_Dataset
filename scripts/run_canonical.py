#!/usr/bin/env python3
"""Run CANONICAL mode: every agent receives the same fixed episode
trajectory from data/public/episodes_public.jsonl. Use this for controlled,
side-by-side comparison of agents.

This script does NOT do interactive/closed-loop evaluation — see
run_interactive.py for that. The two modes are intentionally kept in
separate scripts (agentpn_loop.canonical vs agentpn_loop.interactive).

Usage:
    python scripts/run_canonical.py --agent history_aware
    python scripts/run_canonical.py --agent no_action
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "src"))
from agentpn_loop import baselines, canonical  # noqa: E402
from agentpn_loop.io_utils import CANONICAL_RESULTS_DIR, dump_json, dump_jsonl  # noqa: E402

AGENTS = {
    "no_action": baselines.no_action_agent,
    "history_aware": baselines.history_aware_agent,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--agent", choices=list(AGENTS), default="history_aware")
    ap.add_argument("--out-dir", default=CANONICAL_RESULTS_DIR)
    args = ap.parse_args()

    agent_fn = AGENTS[args.agent]
    outputs, report = canonical.run_canonical(agent_fn)

    outputs_path = os.path.join(args.out_dir, f"{args.agent}_outputs.jsonl")
    report_path = os.path.join(args.out_dir, f"{args.agent}_report.json")
    dump_jsonl(outputs_path, outputs)
    dump_json(report_path, report)

    print(f"[canonical] agent={args.agent} episodes={report['scored_episodes']} "
          f"steps={report['scored_steps']} overall={report['overall_score']}")
    print(f"[canonical] labels: {report['label_counts']}")
    print(f"[canonical] outputs -> {outputs_path}")
    print(f"[canonical] report  -> {report_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
