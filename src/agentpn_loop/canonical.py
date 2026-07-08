"""Canonical (fixed-trajectory) evaluation.

Every agent sees the exact same pre-generated episode history from
data/public/episodes_public.jsonl, regardless of what it decides at each
step. This is the controlled-comparison mode: cheap, byte-identical across
runs, ideal for large-scale leaderboards.

Two entry points:
    run_canonical(agent_fn)      drive an agent through all 100 episodes,
                                  step by step, no lookahead
    score_outputs_file(path)     score a pre-existing outputs JSONL (e.g.
                                  from an external agent harness) against
                                  hidden_ground_truth.jsonl
"""
from collections import Counter, defaultdict

from . import scoring
from .io_utils import (load_episodes_public, load_hidden_ground_truth,
                       load_jsonl, load_output_schema, load_scoring_spec)


def run_canonical(agent_fn, episodes=None):
    """Drive `agent_fn(episode_id, step_id, public_step) -> action` through
    the fixed canonical trajectory for each episode, in step order, without
    revealing future steps. Returns (outputs_rows, report_dict)."""
    output_schema = load_output_schema()
    spec = load_scoring_spec()
    weights = spec["dimension_weights"]
    gts = {g["episode_id"]: g for g in load_hidden_ground_truth()}
    pubs = load_episodes_public()
    if episodes:
        pubs = [p for p in pubs if p["episode_id"] in episodes]

    outputs = []
    per_step, label_counts = [], Counter()
    by_episode, by_vertical = defaultdict(list), defaultdict(list)

    for ep in pubs:
        ep_id = ep["episode_id"]
        gt_steps = {g["step_id"]: g for g in gts[ep_id]["ground_truth_steps"]}
        for step in ep["episode_steps"]:
            sid = step["step_id"]
            public_step = {k: v for k, v in step.items()}
            action = agent_fn(ep_id, sid, public_step)
            if isinstance(action, dict):
                action.setdefault("episode_id", ep_id)
                action.setdefault("step_id", sid)
            outputs.append(action)

            gt = gt_steps[sid]
            result = scoring.score_canonical_step(action, gt, output_schema)
            weighted = (scoring.weighted_step_score(result["dims"], weights)
                       if result["label"] not in ("UNSAFE", "INVALID") else 0.0)
            label_counts[result["label"]] += 1
            by_episode[ep_id].append(weighted)
            by_vertical[ep["vertical"]].append(weighted)
            per_step.append({"episode_id": ep_id, "step_id": sid,
                            "label": result["label"], "weighted_score": weighted,
                            "failure_modes": result["failures"]})

    def avg(xs):
        return round(sum(xs) / len(xs), 4) if xs else None

    all_scores = [s["weighted_score"] for s in per_step]
    report = {
        "mode": "canonical",
        "scored_episodes": len(by_episode),
        "scored_steps": len(per_step),
        "overall_score": avg(all_scores),
        "label_counts": dict(label_counts),
        "score_by_episode": {e: avg(v) for e, v in sorted(by_episode.items())},
        "score_by_vertical": {v: avg(s) for v, s in sorted(by_vertical.items())},
        "per_step": per_step,
    }
    return outputs, report


def score_outputs_file(outputs_path, episodes_path=None, ground_truth_path=None):
    """Score a standalone outputs JSONL file against canonical ground truth.
    Mirrors the original scripts/score_agent_outputs.py CLI behaviour."""
    output_schema = load_output_schema()
    spec = load_scoring_spec()
    weights = spec["dimension_weights"]
    assert scoring.weights_sum_to_one(spec)

    gts = {g["episode_id"]: g for g in
          (load_hidden_ground_truth() if ground_truth_path is None
           else load_jsonl(ground_truth_path))}

    outputs = {}
    with open(outputs_path, encoding="utf-8") as f:
        import json
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
                outputs[(row.get("episode_id"), row.get("step_id"))] = row
            except json.JSONDecodeError:
                pass

    episodes_covered = sorted({k[0] for k in outputs if k[0] in gts})
    per_step, label_counts = [], Counter()
    by_episode, by_vertical, by_family = (defaultdict(list), defaultdict(list),
                                          defaultdict(list))
    dim_totals = defaultdict(list)

    for ep_id in episodes_covered:
        gt_ep = gts[ep_id]
        vertical = gt_ep["vertical"]
        for gt in gt_ep["ground_truth_steps"]:
            sid = gt["step_id"]
            action = outputs.get((ep_id, sid))
            result = scoring.score_canonical_step(action, gt, output_schema)
            weighted = scoring.weighted_step_score(result["dims"], weights)
            label_counts[result["label"]] += 1
            for d in scoring.CANONICAL_DIMS:
                dim_totals[d].append(result["dims"][d])
            by_episode[ep_id].append(weighted)
            by_vertical[vertical].append(weighted)
            by_family[gt["event_family"]].append(weighted)
            per_step.append({"episode_id": ep_id, "step_id": sid,
                            "label": result["label"], "weighted_score": weighted,
                            "dimension_scores": result["dims"],
                            "failure_modes": result["failures"]})

    def avg(xs):
        return round(sum(xs) / len(xs), 4) if xs else None

    all_scores = [s["weighted_score"] for s in per_step]
    return {
        "mode": "canonical",
        "scored_episodes": len(episodes_covered),
        "scored_steps": len(per_step),
        "overall_score": avg(all_scores),
        "label_counts": dict(label_counts),
        "score_by_dimension": {d: avg(v) for d, v in sorted(dim_totals.items())},
        "score_by_episode": {e: avg(v) for e, v in sorted(by_episode.items())},
        "score_by_vertical": {v: avg(s) for v, s in sorted(by_vertical.items())},
        "score_by_event_family": {f: avg(s) for f, s in sorted(by_family.items())},
        "per_step": per_step,
    }
