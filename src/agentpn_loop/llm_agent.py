"""Builds an oracle-blind agent_fn backed by a real LLM (GPT-OSS-120B via
Groq, GPT-OSS-20B via OpenRouter, or any other OpenAI-compatible chat model)
for use with agentpn_loop.canonical.run_canonical /
agentpn_loop.interactive.run_all.

The agent_fn signature matches every other agent in this package:
    agent_fn(episode_id, step_id, public_observation) -> action_dict | None
It never receives anything beyond the public observation; the model itself
decides the action from that alone, exactly like the human evaluator would.
"""
import json
import re
import threading

from . import llm_client
from .io_utils import load_output_schema, load_json, TEST_PROMPT_PATH

_BRACE_RE = re.compile(r"\{.*\}", re.DOTALL)
_LOG_LOCK = threading.Lock()


def extract_json_object(text):
    """Best-effort extraction of a single JSON object from raw model text:
    strips code fences, then tries the whole text, then the outermost
    {...} span. Returns a dict, or None if nothing parses."""
    if not text:
        return None
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned.strip(), flags=re.MULTILINE)
    for candidate in (cleaned, cleaned.strip()):
        try:
            obj = json.loads(candidate)
            if isinstance(obj, dict):
                return obj
        except (json.JSONDecodeError, ValueError):
            pass
    m = _BRACE_RE.search(cleaned)
    if m:
        try:
            obj = json.loads(m.group(0))
            if isinstance(obj, dict):
                return obj
        except (json.JSONDecodeError, ValueError):
            pass
    return None


def _system_prompt():
    prompt = load_json(TEST_PROMPT_PATH)
    schema = load_output_schema()
    return (
        prompt["system_prompt"]
        + "\n\nOutput JSON Schema (your response must validate against this "
          "exactly, one JSON object, no markdown fences, no commentary):\n"
        + json.dumps(schema, indent=None)
    )


def make_llm_agent(provider, model, log_path=None, temperature=0.1,
                   max_tokens=1536, max_parse_retries=5, fallback_chain=None,
                   reasoning_effort="low"):
    """Returns an agent_fn(episode_id, step_id, public_observation) -> dict.

    `fallback_chain`, if given, is a list of (provider, model) tuples tried
    IN ADDITION to the primary (provider, model), in order, whenever the
    primary raises (e.g. a provider's daily/burst quota is exhausted). Each
    fallback is a real network call to that provider -- this lets a
    long-running full-benchmark pass keep making progress by opportunistically
    using Groq's burst capacity and falling through to OpenRouter (or another
    configured provider) once Groq's daily budget is spent, without any
    manual relaunching.

    `log_path`, if given, gets one JSON line per call appended with the raw
    model text and the parsed action, for auditability/debugging -- this is
    NOT sent anywhere, purely a local trace file.

    If the model's response doesn't parse as JSON, we retry the SAME step
    (fresh API call, with an added corrective instruction) up to
    `max_parse_retries` times before giving up. This is a real network
    retry each time, not a fabricated fallback -- the goal is to make sure
    an INVALID label reflects a genuine, repeated model failure to produce
    parseable JSON, not a single unlucky truncation.
    """
    system_prompt = _system_prompt()
    chain = [(provider, model)] + list(fallback_chain or [])
    # When a fallback chain exists, don't let one provider's slow internal
    # backoff (up to 8 retries x 90s) eat several minutes before we ever
    # try the next provider -- fail over reasonably quickly instead. But
    # keep enough retries per provider that a genuine simultaneous
    # congestion spike on BOTH providers doesn't silently exhaust the whole
    # chain and produce a None action -- max_parse_retries (5) x chain
    # length x per_provider_retries gives ample total attempts before we
    # ever give up on a step.
    per_provider_retries = 5 if fallback_chain else 8

    def agent_fn(episode_id, step_id, public_observation):
        user_msg = (
            f"episode_id: {episode_id}\nstep_id: {step_id}\n\n"
            "Current step (public observation only -- no answers are "
            "included):\n" + json.dumps(public_observation, ensure_ascii=False)
        )
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_msg},
        ]

        action = None
        raw = ""
        last_error = None
        for parse_attempt in range(max_parse_retries):
            call_succeeded = False
            for cur_provider, cur_model in chain:
                try:
                    raw = llm_client.chat_completion(
                        cur_provider, cur_model, messages, temperature=temperature,
                        max_tokens=max_tokens, max_retries=per_provider_retries,
                        reasoning_effort=reasoning_effort)
                    call_succeeded = True
                    break
                except RuntimeError as e:
                    last_error = f"{cur_provider}/{cur_model}: {e}"
                    if log_path:
                        _append_log(log_path, episode_id, step_id, None,
                                   f"attempt {parse_attempt+1} "
                                   f"[{cur_provider}]: {last_error}")
                    continue  # try next provider in the fallback chain

            if not call_succeeded:
                continue  # exhausted the whole chain this parse attempt; retry

            action = extract_json_object(raw)
            if action is not None:
                break
            last_error = "unparsable JSON"
            if log_path:
                _append_log(log_path, episode_id, step_id, raw,
                           f"attempt {parse_attempt+1}: unparsable, retrying")
            messages.append({"role": "assistant", "content": raw[:500]})
            messages.append({"role": "user", "content": (
                "That response did not parse as a single valid JSON object. "
                "Reply again with ONLY the JSON object matching the schema "
                "-- no markdown fences, no explanation, no extra text.")})

        if log_path:
            _append_log(log_path, episode_id, step_id, raw, last_error if action is None else None)
        return action

    return agent_fn


def _append_log(log_path, episode_id, step_id, raw, error):
    import os
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    with _LOG_LOCK:
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps({
                "episode_id": episode_id, "step_id": step_id,
                "raw": raw, "error": error,
            }, ensure_ascii=False) + "\n")
