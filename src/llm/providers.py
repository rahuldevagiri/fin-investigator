"""LLM providers behind one small interface, so the rest of the code never depends on one vendor.

  provider: ollama             local model through the Ollama HTTP API (default, qwen2.5:3b-instruct)
  provider: openai_compatible  any server with the OpenAI /v1/chat/completions API; URL, key and
                               model come from .env (LLM_API_BASE_URL, LLM_API_KEY, LLM_API_MODEL)
  provider: none               no LLM: the system answers in extractive mode (quoted evidence only)

Every provider returns an LLMResult with the text, the time and the token counts, so Phase 9 can
compare model sizes on latency and tokens per second.
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass

import requests

from src.utils.config import load_config
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
cfg = load_config()
L = cfg["llm"]


@dataclass
class LLMResult:
    text: str
    model: str
    seconds: float                      # wall time of the whole call (reading the prompt + writing)
    prompt_tokens: int = 0
    completion_tokens: int = 0
    generation_seconds: float = 0.0     # time spent writing the answer only (0 = unknown)

    @property
    def tokens_per_second(self) -> float:
        """Generation speed. Ollama reports the writing time separately; otherwise the wall time
        is used, which also includes reading the prompt (so it is lower)."""
        seconds = self.generation_seconds or self.seconds
        return self.completion_tokens / seconds if seconds else 0.0


class LLMProvider:
    """Interface: chat(system, user) -> LLMResult. `name` is shown in the UI and the logs."""
    name = "base"

    def chat(self, system: str, user: str) -> LLMResult:
        raise NotImplementedError


class OllamaProvider(LLMProvider):
    name = "ollama"

    def __init__(self, model: str | None = None):
        self.model = model or L["model"]
        self.url = L["ollama_base_url"].rstrip("/") + "/api/chat"

    def chat(self, system: str, user: str) -> LLMResult:
        body = {"model": self.model, "stream": False,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                # num_ctx: Ollama's default context (2048 tokens) is too small for 5 passages
                "options": {"temperature": L["temperature"], "num_predict": L["max_tokens"],
                            "num_ctx": L["num_ctx"], "seed": cfg["project"]["seed"]}}
        start = time.perf_counter()
        response = requests.post(self.url, json=body, timeout=L["timeout_seconds"])
        response.raise_for_status()
        data = response.json()
        return LLMResult(data["message"]["content"].strip(), self.model, time.perf_counter() - start,
                         data.get("prompt_eval_count", 0), data.get("eval_count", 0),
                         data.get("eval_duration", 0) / 1e9)       # Ollama reports nanoseconds


    def reset(self) -> None:
        """Unload the model and load it again with a tiny prompt. Ollama caches recent prompts, so a
        prompt it has seen before is read in 2 s instead of 8 s; for fair latency measurements each
        system/run starts with an empty cache. The warm-up keeps the model load time (several
        seconds) out of the first question's time."""
        base = L["ollama_base_url"].rstrip("/")
        requests.post(f"{base}/api/generate", json={"model": self.model, "keep_alive": 0},
                      timeout=L["timeout_seconds"]).raise_for_status()
        self.chat("Reply with OK.", "OK?")


class OpenAICompatibleProvider(LLMProvider):
    name = "openai_compatible"

    def __init__(self, model: str | None = None):
        self.base_url = os.environ.get("LLM_API_BASE_URL", "").rstrip("/")
        self.key = os.environ.get("LLM_API_KEY", "")
        self.model = model or os.environ.get("LLM_API_MODEL", "")
        if not (self.base_url and self.model):
            raise ValueError("openai_compatible needs LLM_API_BASE_URL and LLM_API_MODEL in .env")

    def chat(self, system: str, user: str) -> LLMResult:
        body = {"model": self.model, "temperature": L["temperature"], "max_tokens": L["max_tokens"],
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        headers = {"Authorization": f"Bearer {self.key}"} if self.key else {}
        start = time.perf_counter()
        response = requests.post(f"{self.base_url}/chat/completions", json=body, headers=headers,
                                 timeout=L["timeout_seconds"])
        response.raise_for_status()
        data = response.json()
        usage = data.get("usage", {})
        return LLMResult(data["choices"][0]["message"]["content"].strip(), self.model,
                         time.perf_counter() - start, usage.get("prompt_tokens", 0),
                         usage.get("completion_tokens", 0))


def get_provider(name: str | None = None, model: str | None = None) -> LLMProvider | None:
    """The configured provider, or None for extractive mode. If Ollama is not running, log a
    warning and fall back to extractive mode instead of failing."""
    name = name or L["provider"]
    if name == "none":
        return None
    if name == "openai_compatible":
        return OpenAICompatibleProvider(model)
    if name == "ollama":
        provider = OllamaProvider(model)
        try:
            requests.get(L["ollama_base_url"], timeout=3).raise_for_status()
        except requests.RequestException:
            log.warning("Ollama is not reachable at %s: extractive mode", L["ollama_base_url"])
            return None
        return provider
    raise ValueError(f"unknown llm.provider: {name}")
