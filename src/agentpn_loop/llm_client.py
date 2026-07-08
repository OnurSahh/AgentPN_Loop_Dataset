"""Minimal, dependency-free chat-completions client for Groq and OpenRouter
(both OpenAI-compatible), with adaptive rate limiting and retry/backoff.

Credentials are never hardcoded: they are read from environment variables
(GROQ_API_KEY, OPENROUTER_API_KEY) or from a local .env-style file whose path
is passed explicitly. Nothing in this module writes a key to disk or prints
one.
"""
import json
import os
import threading
import time
import urllib.error
import urllib.request

PROVIDER_ENDPOINTS = {
    "groq": "https://api.groq.com/openai/v1/chat/completions",
    "openrouter": "https://openrouter.ai/api/v1/chat/completions",
    "ollama": "http://localhost:11434/v1/chat/completions",
}
PROVIDER_ENV_KEYS = {
    "groq": "GROQ_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
    "ollama": None,  # local server, no auth required
}


def load_env_file(path):
    """Load KEY=VALUE lines from a local file into os.environ (only if the
    key is not already set). Safe no-op if the file does not exist."""
    if not path or not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


class RateLimiter:
    """Tracks the last known remaining-tokens/requests headers per provider
    and sleeps proactively when headroom gets low, instead of only reacting
    to 429s after the fact."""

    # Minimum seconds between consecutive calls to a provider. Groq and
    # OpenRouter enforce per-account (not per-connection) rate limits, so
    # concurrent callers don't increase approved throughput -- they only
    # cause more simultaneous 429s. These intervals are tuned for the
    # single-worker case, which is what we use against both providers.
    # Ollama is a local, unmetered server -- effectively no pacing.
    MIN_INTERVAL = {"groq": 13.0, "openrouter": 8.0, "ollama": 0.2}

    def __init__(self):
        self.state = {}
        self.last_call_at = {}
        self._lock = threading.Lock()

    def note(self, provider, headers):
        rem_tok = headers.get("x-ratelimit-remaining-tokens")
        rem_req = headers.get("x-ratelimit-remaining-requests")
        reset_tok = headers.get("x-ratelimit-reset-tokens")
        with self._lock:
            self.state[provider] = {
                "remaining_tokens": int(rem_tok) if rem_tok and rem_tok.isdigit() else None,
                "remaining_requests": int(rem_req) if rem_req and rem_req.isdigit() else None,
                "reset_tokens": reset_tok,
            }

    def pace(self, provider):
        """Block until at least MIN_INTERVAL seconds have passed since the
        last call to this provider (simple token-bucket-of-one pacing).
        Thread-safe: concurrent callers serialize on the reservation so two
        threads never both think the slot is free at once, but the actual
        sleep happens outside the lock so threads don't block each other's
        unrelated work."""
        min_interval = self.MIN_INTERVAL.get(provider, 5.0)
        with self._lock:
            last = self.last_call_at.get(provider)
            now = time.time()
            wait = 0.0
            if last is not None:
                wait = min_interval - (now - last)
            reserved_at = max(now, (last or now) + min_interval)
            self.last_call_at[provider] = reserved_at
        if wait > 0:
            time.sleep(wait)

    def maybe_wait(self, provider, min_tokens_headroom=1500):
        with self._lock:
            s = self.state.get(provider)
        if not s:
            return
        rt = s.get("remaining_tokens")
        if rt is not None and rt < min_tokens_headroom:
            time.sleep(25)


_LIMITER = RateLimiter()


def chat_completion(provider, model, messages, api_key=None, temperature=0.2,
                    max_tokens=1536, timeout=90, max_retries=8,
                    reasoning_effort="low"):
    """Call an OpenAI-compatible /chat/completions endpoint. Returns the
    assistant message content (str) or raises RuntimeError after exhausting
    retries. Applies adaptive throttling and exponential backoff on 429/5xx.

    GPT-OSS models emit hidden reasoning tokens before the visible content;
    `reasoning_effort="low"` keeps that budget small so `max_tokens` isn't
    consumed by reasoning before any JSON content is produced.
    """
    env_key = PROVIDER_ENV_KEYS[provider]
    api_key = api_key or (os.environ.get(env_key) if env_key else None)
    if env_key and not api_key:
        raise RuntimeError(f"No API key available for provider={provider}")

    url = PROVIDER_ENDPOINTS[provider]
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if reasoning_effort:
        payload["reasoning_effort"] = reasoning_effort
    body = json.dumps(payload).encode()
    if provider == "ollama":
        timeout = max(timeout, 480)  # local CPU inference can be slow

    _LIMITER.maybe_wait(provider)

    last_err = None
    for attempt in range(max_retries):
        _LIMITER.pace(provider)
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "AgentPN-Loop-Eval/1.0",
        }
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        req = urllib.request.Request(url, data=body, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                _LIMITER.note(provider, {k.lower(): v for k, v in r.headers.items()})
                data = json.load(r)
                if "choices" not in data or not data["choices"]:
                    last_err = RuntimeError(f"no choices in response: {json.dumps(data)[:300]}")
                    wait = min(90, 12 * (attempt + 1))
                    time.sleep(wait)
                    continue
                msg = data["choices"][0]["message"]
                content = msg.get("content") or ""
                if not content and msg.get("reasoning"):
                    # model spent the whole budget reasoning; give it more
                    # room once rather than silently returning empty. Cap
                    # growth harder for local CPU inference (ollama), where
                    # a large max_tokens can mean many extra minutes per call.
                    growth_cap = 4096
                    if payload["max_tokens"] >= growth_cap:
                        last_err = RuntimeError("empty content at max growth cap")
                        break
                    last_err = RuntimeError("empty content, reasoning truncated")
                    payload["max_tokens"] = min(growth_cap, payload["max_tokens"] * 2)
                    body = json.dumps(payload).encode()
                    time.sleep(1)
                    continue
                return content
        except urllib.error.HTTPError as e:
            last_err = e
            headers = {k.lower(): v for k, v in e.headers.items()} if e.headers else {}
            _LIMITER.note(provider, headers)
            if e.code in (429, 500, 502, 503, 504):
                wait = min(90, 12 * (attempt + 1))
                time.sleep(wait)
                continue
            # non-retryable (400/401/402/...): surface immediately
            try:
                detail = e.read().decode()[:300]
            except Exception:
                detail = ""
            raise RuntimeError(f"{provider} HTTP {e.code}: {detail}")
        except (urllib.error.URLError, TimeoutError) as e:
            last_err = e
            time.sleep(min(30, (2 ** attempt) * 2))
            continue
    raise RuntimeError(f"{provider} failed after {max_retries} retries: {last_err}")
