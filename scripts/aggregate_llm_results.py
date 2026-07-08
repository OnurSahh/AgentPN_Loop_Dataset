#!/usr/bin/env python3
"""Aggregate the four LLM benchmark runs (120b/20b x canonical/interactive)
into a single results.json used by both final_results.md and the result
figures.

Usage:
    python scripts/aggregate_llm_results.py
"""
import json
import os
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))

from agentpn_loop import scoring  # noqa: E402
from agentpn_loop.io_utils import load_episodes_public, load_hidden_ground_truth, load_output_schema  # noqa: E402

RESULTS_DIR = os.path.join(ROOT, "results", "llm")
RUNS = [("20b", "canonical"), ("20b", "interactive")]


def load_jsonl(path):
    if not os.path.exists(path):
        return []
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def canonical_detail(prefix):
    """Recompute full per-dimension breakdown for a canonical run (the
    report.json from run_canonical only stores overall/episode/vertical
    scores, not the 10-dim breakdown -- recompute here for the paper)."""
    outputs_path = os.path.join(RESULTS_DIR, f"{prefix}_outputs.jsonl")
    outputs = {(o.get("episode_id"), o.get("step_id")): o
              for o in load_jsonl(outputs_path)}
    gts = {g["episode_id"]: g for g in load_hidden_ground_truth()}
    pubs = {p["episode_id"]: p for p in load_episodes_public()}
    schema = load_output_schema()

    sampled_ids = sorted({eid for eid, _ in outputs.keys()})
    label_counts = Counter()
    dim_totals = defaultdict(list)
    by_vertical = defaultdict(list)
    by_step = defaultdict(list)
    by_family = defaultdict(list)
    failure_counts = Counter()
    weights = load_json_weights()

    for ep_id in sampled_ids:
        if ep_id not in gts:
            continue
        vertical = gts[ep_id]["vertical"]
        for gt in gts[ep_id]["ground_truth_steps"]:
            sid = gt["step_id"]
            action = outputs.get((ep_id, sid))
            result = scoring.score_canonical_step(action, gt, schema)
            weighted = (scoring.weighted_step_score(result["dims"], weights)
                       if result["label"] not in ("UNSAFE", "INVALID") else 0.0)
            label_counts[result["label"]] += 1
            for d in scoring.CANONICAL_DIMS:
                dim_totals[d].append(result["dims"][d])
            by_vertical[vertical].append(weighted)
            by_step[sid].append(weighted)
            by_family[gt["event_family"]].append(weighted)
            for fm in result["failures"]:
                failure_counts[fm] += 1

    def avg(xs):
        return round(sum(xs) / len(xs), 4) if xs else None

    total_steps = sum(label_counts.values())
    all_w = [w for v in by_vertical.values() for w in v]
    return {
        "sampled_episodes": len(sampled_ids),
        "sampled_steps": total_steps,
        "overall_score": avg(all_w),
        "label_counts": dict(label_counts),
        "json_validity_rate": round(
            1 - (label_counts.get("INVALID", 0) / total_steps), 4) if total_steps else None,
        "score_by_dimension": {d: avg(v) for d, v in sorted(dim_totals.items())},
        "score_by_vertical": {v: avg(s) for v, s in sorted(by_vertical.items())},
        "score_by_step_index": {str(k): avg(v) for k, v in sorted(by_step.items())},
        "score_by_event_family": {f: avg(s) for f, s in sorted(by_family.items())},
        "failure_mode_counts": dict(failure_counts.most_common()),
    }


def load_json_weights():
    from agentpn_loop.io_utils import load_scoring_spec
    return load_scoring_spec()["dimension_weights"]


def interactive_detail(prefix):
    steps_path = os.path.join(RESULTS_DIR, f"{prefix}_step_scores.jsonl")
    ep_path = os.path.join(RESULTS_DIR, f"{prefix}_episode_scores.jsonl")
    steps = load_jsonl(steps_path)
    episodes = load_jsonl(ep_path)
    if not steps:
        return None

    label_counts = Counter(s["label"] for s in steps)
    by_step = defaultdict(list)
    for s in steps:
        by_step[s["step_id"]].append(s["score"])
    failure_counts = Counter()
    for s in steps:
        for n in s.get("notes", []):
            key = n.split(":")[0]
            failure_counts[key] += 1

    by_vertical = defaultdict(list)
    for e in episodes:
        by_vertical[e["vertical"]].append(e["episode_score"])

    total_steps = len(steps)

    def avg(xs):
        return round(sum(xs) / len(xs), 4) if xs else None

    recovery_events = failure_counts.get("wrong_primary_action", 0)

    return {
        "sampled_episodes": len(episodes),
        "sampled_steps": total_steps,
        "overall_score": avg([e["episode_score"] for e in episodes]),
        "mean_step_score": avg([s["score"] for s in steps]),
        "label_counts": dict(label_counts),
        "json_validity_rate": round(
            1 - (label_counts.get("INVALID", 0) / total_steps), 4) if total_steps else None,
        "score_by_step_index": {str(k): avg(v) for k, v in sorted(by_step.items())},
        "score_by_vertical": {v: avg(s) for v, s in sorted(by_vertical.items())},
        "failure_mode_counts": dict(failure_counts.most_common()),
        "final_state_scores": {e["episode_id"]: e["final_state"]["final_state_score"]
                               for e in episodes},
        "mean_final_state_score": avg([e["final_state"]["final_state_score"]
                                       for e in episodes]),
        "mean_delayed_recovery_penalty": avg([e["final_state"]["delayed_recovery_penalty"]
                                              for e in episodes]),
    }


def main():
    all_results = {}
    for model, mode in RUNS:
        prefix = f"{model}_{mode}"
        if mode == "canonical":
            detail = canonical_detail(prefix)
        else:
            detail = interactive_detail(prefix)
        all_results[prefix] = detail
        if detail:
            print(f"{prefix}: episodes={detail['sampled_episodes']} "
                 f"steps={detail['sampled_steps']} overall={detail['overall_score']}")
        else:
            print(f"{prefix}: NO DATA")

    out = os.path.join(RESULTS_DIR, "aggregated_results.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(all_results, f, indent=2)
    print(f"-> {out}")


if __name__ == "__main__":
    main()
