#!/usr/bin/env python3
"""Score a standalone canonical-mode outputs file against
data/hidden/hidden_ground_truth.jsonl. For scoring your own agent's run:
produce one JSON object per step (schema: data/public/output_schema.json),
one per line, then run this script.

Usage:
    python scripts/score_outputs.py \
        --outputs my_agent_outputs.jsonl \
        --report my_scoring_report.json
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "src"))
from agentpn_loop import canonical  # noqa: E402
from agentpn_loop.io_utils import dump_json  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outputs", required=True)
    ap.add_argument("--report", required=True)
    args = ap.parse_args()

    report = canonical.score_outputs_file(args.outputs)
    dump_json(args.report, report)
    print(f"[score] episodes={report['scored_episodes']} "
          f"steps={report['scored_steps']} overall={report['overall_score']}")
    print(f"[score] labels: {report['label_counts']}")
    print(f"[score] report -> {args.report}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
