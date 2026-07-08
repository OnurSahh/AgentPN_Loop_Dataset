#!/usr/bin/env python3
"""Run a real GPT-OSS model against the FULL AgentPN Loop benchmark (all 100
episodes, 1,000 decision points) in canonical or interactive mode, via Groq,
OpenRouter, and/or a local Ollama server.

Usage:
    python scripts/run_llm_benchmark.py --model 120b --mode canonical
    python scripts/run_llm_benchmark.py --model 20b  --mode interactive
    python scripts/run_llm_benchmark.py --model 20b  --mode interactive --provider ollama

Default model/provider allocation (overridable with --provider):
    120b -> Groq, falling back to OpenRouter when Groq's daily token quota
            for gpt-oss-120b is exhausted (~200k tokens/day on the free
            tier -- roughly 100 of our calls -- so the fallback is expected
            to activate partway through every full run)
    20b  -> OpenRouter (free tier), falling back to a local Ollama server

Both modes are resumable at episode granularity: if the process is
interrupted, rerunning the same command skips episodes already present in
the output files and appends the rest, so a long full-benchmark run can
survive being restarted any number of times without repeating work or
losing data.
"""
import argparse
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))

from agentpn_loop import canonical, interactive, llm_agent, llm_client, scoring  # noqa: E402
from agentpn_loop.io_utils import load_anchors, load_output_schema, load_scoring_spec  # noqa: E402
from agentpn_loop.state import VERTICALS  # noqa: E402

ENV_FILE = (r"C:\Users\onurs\AppData\Local\Temp\claude\D--Desktop-Research-AGENTPNLOOP"
           r"\62951869-9ec2-426f-9bb8-521783604756\scratchpad\.env")

MODEL_CONFIG = {
    "qwen3": {"provider": "ollama", "model": "qwen3:8b",
             "label": "Qwen3-8B",
             "fallback": []},
    "20b": {"provider": "ollama", "model": "gpt-oss:20b",
           "label": "GPT-OSS-20B",
           "fallback": [("openrouter", "openai/gpt-oss-20b:free")]},
}
OLLAMA_MODEL_IDS = {"qwen3": "qwen3:8b", "20b": "gpt-oss:20b"}

# Full benchmark: every episode in every vertical (100 episodes total).
FULL_EPISODE_IDS = []
FULL_VERTICAL_PAIRS = []
for _vertical, _cfg in VERTICALS.items():
    for _n in range(1, _cfg["count"] + 1):
        FULL_EPISODE_IDS.append(f"{_cfg['prefix']}_{_n:03d}")
        FULL_VERTICAL_PAIRS.append((_vertical, _n))
assert len(FULL_EPISODE_IDS) == 100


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


def run_canonical_eval(agent_fn, out_prefix, results_dir, workers=1):
    """Canonical run, resumable: skips any episode_id already fully present
    (10 steps) in the outputs file. Canonical steps have no cross-step or
    cross-episode state dependency (each step is scored against a fixed,
    pre-generated trajectory), so with workers>1 they are dispatched to a
    thread pool -- purely a wall-clock speedup, identical calls and scoring
    either way."""
    pubs = {p["episode_id"]: p for p in
           load_jsonl(os.path.join(ROOT, "data", "public", "episodes_public.jsonl"))}

    outputs_path = os.path.join(results_dir, f"{out_prefix}_outputs.jsonl")
    os.makedirs(results_dir, exist_ok=True)

    existing = load_jsonl(outputs_path)
    counts = {}
    for row in existing:
        counts[row.get("episode_id")] = counts.get(row.get("episode_id"), 0) + 1
    done_ids = {eid for eid, c in counts.items() if c >= 10}
    if done_ids:
        print(f"[{out_prefix}] resuming: {len(done_ids)}/100 episode(s) "
             f"already complete", flush=True)

    remaining = [eid for eid in FULL_EPISODE_IDS if eid not in done_ids]
    tasks = []  # (ep_id, step_dict)
    for ep_id in remaining:
        for step in pubs[ep_id]["episode_steps"]:
            tasks.append((ep_id, dict(step)))

    write_lock = threading.Lock()
    progress_lock = threading.Lock()
    done_count = [0]
    total = len(tasks)

    def worker(ep_id, step):
        sid = step["step_id"]
        action = agent_fn(ep_id, sid, step)
        if isinstance(action, dict):
            action.setdefault("episode_id", ep_id)
            action.setdefault("step_id", sid)
            row = action
        else:
            row = {"episode_id": ep_id, "step_id": sid, "primary_action": None}
        with write_lock:
            with open(outputs_path, "a", encoding="utf-8") as f_out:
                f_out.write(json.dumps(row, ensure_ascii=False) + "\n")
        with progress_lock:
            done_count[0] += 1
            if done_count[0] % 10 == 0 or done_count[0] == total:
                print(f"[{out_prefix}] {done_count[0]}/{total} remaining "
                     f"steps done ({len(done_ids)*10 + done_count[0]}/1000 "
                     "total)", flush=True)
        return True

    if workers > 1 and tasks:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            futures = [ex.submit(worker, ep_id, step) for ep_id, step in tasks]
            for fut in as_completed(futures):
                fut.result()  # surface exceptions immediately
    else:
        for ep_id, step in tasks:
            worker(ep_id, step)

    # score everything now on disk
    report = canonical.score_outputs_file(outputs_path)
    with open(os.path.join(results_dir, f"{out_prefix}_report.json"), "w",
              encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    return report


def run_interactive_eval(agent_fn, out_prefix, results_dir, workers=1,
                         agent_fns=None):
    """Interactive run, resumable at episode granularity. Steps WITHIN an
    episode are sequential (each depends on state left by the last), but
    different episodes are fully independent of each other, so with
    workers>1 whole episodes are dispatched to a thread pool -- each
    episode still runs its 10 steps in order internally.

    If `agent_fns` (a list) is given instead of a single `agent_fn`, it is
    treated as a real multi-provider pool: remaining episodes are assigned
    round-robin across the list (episode index % len(agent_fns)), so each
    provider handles a fully independent subset concurrently -- genuine
    parallel throughput, since each provider's own rate limit is
    independent of the others (unlike N workers hammering ONE provider,
    which just produces more simultaneous 429s)."""
    anchors = load_anchors()
    output_schema = load_output_schema()

    outputs_path = os.path.join(results_dir, f"{out_prefix}_outputs.jsonl")
    trans_path = os.path.join(results_dir, f"{out_prefix}_transitions.jsonl")
    steps_path = os.path.join(results_dir, f"{out_prefix}_step_scores.jsonl")
    ep_path = os.path.join(results_dir, f"{out_prefix}_episode_scores.jsonl")
    os.makedirs(results_dir, exist_ok=True)

    done_episode_ids = {r["episode_id"] for r in load_jsonl(ep_path)}
    all_episode_rows = load_jsonl(ep_path)
    if done_episode_ids:
        print(f"[{out_prefix}] resuming: {len(done_episode_ids)}/100 episode(s) "
             f"already complete", flush=True)

    remaining = [(v, n) for v, n in FULL_VERTICAL_PAIRS
                if f"{VERTICALS[v]['prefix']}_{n:03d}" not in done_episode_ids]

    write_lock = threading.Lock()
    progress_lock = threading.Lock()
    done_count = [0]
    total = len(remaining)
    pool = agent_fns or [agent_fn]

    def worker(idx, vertical, num):
        episode_id = f"{VERTICALS[vertical]['prefix']}_{num:03d}"
        cur_agent_fn = pool[idx % len(pool)]
        result = interactive.run_episode(vertical, num, anchors, cur_agent_fn,
                                         output_schema)
        with write_lock:
            with open(outputs_path, "a", encoding="utf-8") as f_out, \
                 open(trans_path, "a", encoding="utf-8") as f_trans, \
                 open(steps_path, "a", encoding="utf-8") as f_steps, \
                 open(ep_path, "a", encoding="utf-8") as f_ep:
                for s in result["steps"]:
                    row = dict(s["agent_action"]) if isinstance(s["agent_action"], dict) else {}
                    row.setdefault("episode_id", result["episode_id"])
                    row.setdefault("step_id", s["step_id"])
                    f_out.write(json.dumps(row, ensure_ascii=False) + "\n")
                    f_trans.write(json.dumps({
                        "episode_id": result["episode_id"], "step_id": s["step_id"],
                        "step_name": s["step_name"],
                        "public_observation": s["public_observation"],
                    }, ensure_ascii=False) + "\n")
                    f_steps.write(json.dumps({
                        "episode_id": result["episode_id"], "step_id": s["step_id"],
                        **s["step_result"],
                    }, ensure_ascii=False) + "\n")
                ep_row = {
                    "episode_id": result["episode_id"], "vertical": result["vertical"],
                    "storyline_template": result["storyline_template"],
                    "cumulative_step_score": result["cumulative_step_score"],
                    "final_state": result["final_state"],
                    "episode_score": result["episode_score"],
                }
                f_ep.write(json.dumps(ep_row, ensure_ascii=False) + "\n")
        with progress_lock:
            all_episode_rows.append(ep_row)
            done_episode_ids.add(episode_id)
            done_count[0] += 1
            print(f"[{out_prefix}] episode {episode_id} done "
                 f"[{len(done_episode_ids)}/100]", flush=True)
        return True

    effective_workers = max(workers, len(pool))
    if effective_workers > 1 and remaining:
        with ThreadPoolExecutor(max_workers=effective_workers) as ex:
            futures = [ex.submit(worker, i, v, n) for i, (v, n) in enumerate(remaining)]
            for fut in as_completed(futures):
                fut.result()
    else:
        for i, (vertical, num) in enumerate(remaining):
            worker(i, vertical, num)

    scores = [r["episode_score"] for r in all_episode_rows]
    report = {
        "mode": "interactive",
        "episodes_run": len(all_episode_rows),
        "overall_benchmark_score": round(sum(scores) / len(scores), 4),
        "min_episode_score": round(min(scores), 4),
        "max_episode_score": round(max(scores), 4),
    }
    with open(os.path.join(results_dir, f"{out_prefix}_report.json"), "w",
              encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", choices=["qwen3", "20b"], required=True)
    ap.add_argument("--mode", choices=["canonical", "interactive"], required=True)
    ap.add_argument("--results-dir", default=os.path.join(ROOT, "results", "llm"))
    ap.add_argument("--provider", choices=["groq", "openrouter", "ollama"],
                    default=None,
                    help="Override the default provider (disables the "
                         "built-in fallback chain for this run unless "
                         "--fallback is also given).")
    ap.add_argument("--fallback", choices=["groq", "openrouter", "ollama"],
                    default=None,
                    help="Explicit single fallback provider to pair with "
                         "--provider (e.g. --provider openrouter --fallback "
                         "groq), so two runs of the same model can be split "
                         "across two different primary providers instead of "
                         "both defaulting to the same one.")
    ap.add_argument("--workers", type=int, default=4,
                    help="Concurrent worker threads. Canonical: one worker "
                         "per in-flight step (fully independent). "
                         "Interactive: one worker per in-flight episode "
                         "(steps within an episode stay sequential). "
                         "Set to 1 for the old strictly-serial behavior.")
    ap.add_argument("--pool", default=None,
                    help="Comma-separated list of providers to run as a "
                         "real concurrent pool (e.g. groq,openrouter,ollama). "
                         "Remaining episodes are assigned round-robin, one "
                         "provider each, running truly in parallel -- each "
                         "provider's rate limit is independent, so this "
                         "actually speeds things up (unlike N workers all "
                         "hitting the same provider). Interactive mode only. "
                         "Overrides --provider/--fallback.")
    args = ap.parse_args()

    llm_client.load_env_file(ENV_FILE)

    # Canonical model id per (model, provider) -- explicit, not derived by
    # string surgery on whatever the default provider's id happens to look
    # like (that broke when the default provider for a model was switched).
    PROVIDER_MODEL_IDS = {
        "qwen3": {"ollama": "qwen3:8b"},
        "20b": {"groq": "openai/gpt-oss-20b",
               "openrouter": "openai/gpt-oss-20b:free",
               "ollama": "gpt-oss:20b"},
    }

    cfg = dict(MODEL_CONFIG[args.model])
    fallback_chain = cfg.get("fallback", [])
    if args.provider:
        cfg["provider"] = args.provider
        cfg["model"] = PROVIDER_MODEL_IDS[args.model][args.provider]
        fallback_chain = []
        if args.fallback:
            fallback_chain = [(args.fallback,
                              PROVIDER_MODEL_IDS[args.model][args.fallback])]

    out_prefix = f"{args.model}_{args.mode}"
    log_path = os.path.join(args.results_dir, "logs", f"{out_prefix}_raw.jsonl")

    reasoning_effort = None if args.model == "qwen3" else "low"
    t0 = time.time()

    agent_fns = None
    if args.pool:
        providers = [p.strip() for p in args.pool.split(",") if p.strip()]
        agent_fns = []
        for prov in providers:
            model_id = PROVIDER_MODEL_IDS[args.model][prov]
            pool_log = os.path.join(args.results_dir, "logs",
                                    f"{out_prefix}_raw_{prov}.jsonl")
            # Fall back to the other pool providers (in order) so a
            # congested provider fails over instead of stalling the whole
            # episode for minutes on repeated 429s.
            fb = [(p, PROVIDER_MODEL_IDS[args.model][p])
                 for p in providers if p != prov]
            agent_fns.append(llm_agent.make_llm_agent(
                prov, model_id, log_path=pool_log,
                fallback_chain=fb,
                reasoning_effort=reasoning_effort))
        print(f"[run] model={cfg['label']} POOL={providers} mode={args.mode}")
        agent_fn = agent_fns[0]
    else:
        print(f"[run] model={cfg['label']} provider={cfg['provider']} "
             f"api_model={cfg['model']} mode={args.mode} "
             f"fallback_chain={fallback_chain}")
        agent_fn = llm_agent.make_llm_agent(cfg["provider"], cfg["model"],
                                            log_path=log_path,
                                            fallback_chain=fallback_chain,
                                            reasoning_effort=reasoning_effort)

    if args.mode == "canonical":
        report = run_canonical_eval(agent_fn, out_prefix, args.results_dir,
                                    workers=args.workers)
    else:
        report = run_interactive_eval(agent_fn, out_prefix, args.results_dir,
                                      workers=args.workers, agent_fns=agent_fns)

    dt = time.time() - t0
    print(f"[run] done in {dt:.1f}s -> {json.dumps(report, indent=2)[:500]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
