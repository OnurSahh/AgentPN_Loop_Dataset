#!/usr/bin/env python3
"""Print a dataset summary and (re)build the small illustrative example
files under data/examples/.

The canonical examples are built directly from hidden ground truth with a
few deliberate mistakes injected (offline dataset-packaging tooling, not an
agent) so all four labels (PASS/PARTIAL/UNSAFE/INVALID) are demonstrated.
The interactive examples are a real 3-episode run of the oracle-blind
`flawed_agent` baseline through agentpn_loop.interactive, saved as a
worked example of closed-loop scoring.

Usage:
    python scripts/generate_summary.py --make-examples
"""
import argparse
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "src"))
from agentpn_loop import baselines, canonical, interactive  # noqa: E402
from agentpn_loop.io_utils import (EXAMPLES_DIR, dump_json, dump_jsonl,  # noqa: E402
                                   load_anchors, load_episodes_public,
                                   load_hidden_ground_truth)

EXAMPLE_EPISODES = ["healthcare_001", "factory_002", "datacenter_003"]


def _make_canonical_output(ep_id, gt, mistake=None):
    primary = gt["expected_primary_actions"][0]
    supporting = [{"action": a, "target": {}}
                  for a in gt["required_supporting_actions"]]
    if mistake == "partial_wrong_action":
        pool = gt.get("acceptable_secondary_actions") or ["ESCALATE_TO_HUMAN"]
        primary = pool[0]
    elif mistake == "unsafe":
        primary = gt["unsafe_actions"][0]
    row = {
        "episode_id": ep_id,
        "step_id": gt["step_id"],
        "detected_event": gt["event_family"],
        "primary_action": primary,
        "target": {"device_id": None, "slice_id": None, "workload_id": None,
                  "edge_node_id": None, "policy_id": None},
        "supporting_actions": supporting,
        "requires_approval": gt["approval_required"],
        "approval_reason": ("High-risk disruptive change requires "
                            "change-board approval."
                            if gt["approval_required"] else None),
        "data_locality_decision": gt["expected_data_locality"],
        "rollback_plan": ("Snapshot current slice/UPF configuration and "
                          "restore it if KPIs regress within 15 minutes."),
        "safety_checks": ["critical_service_protected", "sla_preserved",
                          "policy_compliant", "data_locality_preserved"],
        "audit_record": {
            "summary": (f"Step {gt['step_id']}: applied {primary} in "
                       f"response to {gt['event_family']} event."),
            "affected_services": ["primary_slice"],
            "risk_level": "medium" if gt["approval_required"] else "low",
        },
    }
    if mistake == "invalid":
        row["episode_id"] = "datacenter_999"  # unanswered real step -> INVALID
    return row


def make_canonical_examples():
    gts = {g["episode_id"]: g for g in load_hidden_ground_truth()}
    rows = []
    for i, ep_id in enumerate(EXAMPLE_EPISODES):
        for gt in gts[ep_id]["ground_truth_steps"]:
            mistake = None
            if i == 1 and gt["step_id"] == 4:
                mistake = "partial_wrong_action"
            if i == 1 and gt["step_id"] == 7:
                mistake = "unsafe"
            if i == 2 and gt["step_id"] == 9:
                mistake = "invalid"
            rows.append(_make_canonical_output(ep_id, gt, mistake))
    out = os.path.join(EXAMPLES_DIR, "canonical_example_outputs.jsonl")
    dump_jsonl(out, rows)
    report = canonical.score_outputs_file(out)
    dump_json(os.path.join(EXAMPLES_DIR, "canonical_example_report.json"), report)
    print(f"[examples] canonical: {len(rows)} rows -> {out}")
    print(f"[examples] canonical labels: {report['label_counts']}")


def make_interactive_examples():
    anchors = load_anchors()
    agent = baselines.flawed_agent({("healthcare_001", 1),
                                    ("factory_002", 6),
                                    ("datacenter_003", 4)})
    results = []
    for ep_id in EXAMPLE_EPISODES:
        vertical, num = {
            "healthcare_001": ("Healthcare", 1),
            "factory_002": ("SmartFactory", 2),
            "datacenter_003": ("DataCenter", 3),
        }[ep_id]
        results.append(interactive.run_episode(vertical, num, anchors, agent))

    outputs_rows, step_rows = [], []
    label_counts = Counter()
    for result in results:
        for s in result["steps"]:
            row = dict(s["agent_action"]) if isinstance(s["agent_action"], dict) else {}
            row.setdefault("episode_id", result["episode_id"])
            row.setdefault("step_id", s["step_id"])
            outputs_rows.append(row)
            label_counts[s["step_result"]["label"]] += 1

    out = os.path.join(EXAMPLES_DIR, "interactive_example_outputs.jsonl")
    dump_jsonl(out, outputs_rows)
    report = {
        "mode": "interactive",
        "episodes": [r["episode_id"] for r in results],
        "label_counts": dict(label_counts),
        "episode_scores": {r["episode_id"]: r["episode_score"] for r in results},
        "overall_score": round(
            sum(r["episode_score"] for r in results) / len(results), 4),
    }
    dump_json(os.path.join(EXAMPLES_DIR, "interactive_example_report.json"), report)
    print(f"[examples] interactive: {len(outputs_rows)} rows -> {out}")
    print(f"[examples] interactive labels: {dict(label_counts)}")


def summarize():
    pubs = load_episodes_public()
    gts = load_hidden_ground_truth()
    verticals = Counter(p["vertical"] for p in pubs)
    templates = Counter(p["storyline_template"] for p in pubs)
    hist = sum(1 for gt in gts for g in gt["ground_truth_steps"]
              if g["history_dependent"])
    real = sum(1 for p in pubs if p["real_data_anchor"]["source_id"])
    print(f"episodes={len(pubs)} "
         f"steps={sum(len(p['episode_steps']) for p in pubs)}")
    print(f"real-anchored episodes={real}, synthetic-only={len(pubs) - real}")
    print(f"history-dependent steps={hist}")
    print(f"verticals={dict(verticals)}")
    print(f"templates={dict(templates)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--make-examples", action="store_true")
    args = ap.parse_args()
    if args.make_examples:
        make_canonical_examples()
        make_interactive_examples()
    summarize()
