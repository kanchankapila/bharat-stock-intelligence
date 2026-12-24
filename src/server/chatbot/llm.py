import json
import os
import re
import sys
import time
import logging

import requests

logger = logging.getLogger(__name__)

# ponytail: Ollama removed 2026-08-20 (local model didn't fit this box's VRAM; see
# measurement.md/CLAUDE.md session notes). LM Studio (OpenAI-compatible, local) is used whenever
# LM_STUDIO_BASE_URL is set, a Gemini key or not (AF-20261202-04; 2026-12-17); Gemini is the backend
# only when LM Studio is unconfigured or LLM_PROVIDER=gemini.
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
# 2026-09-20: gemini-2.0-flash RETIRED by Google (404 on every call) -> gemini-3.6-flash
# per the API's own replacement recommendation (same fix as geminiService.ts).
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.6-flash")

_cached_llm = None

_THINK = re.compile(r"<think>.*?</think>", re.S)


def _lm_studio_url() -> str:
    return (os.getenv("LM_STUDIO_BASE_URL") or os.getenv("AI_PROVIDER_LM_STUDIO_BASE_URL", "")).rstrip("/")


def _load_langchain_without_torch():
    """langchain_core.language_models imports transformers, and so torch (+886 MB for the life of the
    chatbot), only to offer a GPT-2 token counter. It treats a missing transformers as normal, so hide it
    for that one import."""
    if "transformers" in sys.modules:
        return
    sys.modules["transformers"] = None
    try:
        import langchain_core.language_models.chat_models  # noqa: F401
    finally:
        del sys.modules["transformers"]


def _make_lm_studio_chat():
    from langchain_core.language_models.chat_models import BaseChatModel
    from langchain_core.messages import AIMessage, AIMessageChunk
    from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult

    roles = {"human": "user", "ai": "assistant", "system": "system"}

    class LMStudioChat(BaseChatModel):
        base_url: str
        model: str = "qwen3-8b"
        timeout: float = 300.0

        @property
        def _llm_type(self) -> str:
            return "lmstudio"

        def _payload(self, messages, stream: bool):
            return {
                "model": self.model,
                "messages": [{"role": roles.get(m.type, "user"), "content": str(m.content)} for m in messages],
                "stream": stream,
            }

        def _generate(self, messages, stop=None, run_manager=None, **kwargs):
            r = requests.post(f"{self.base_url}/chat/completions", json=self._payload(messages, False),
                              headers={"Authorization": f"Bearer {os.getenv('LM_STUDIO_API_KEY') or os.getenv('AI_PROVIDER_LM_STUDIO_API_KEY', 'sk-lmstudio')}"},
                              timeout=self.timeout)
            r.raise_for_status()
            text = _THINK.sub("", r.json()["choices"][0]["message"]["content"] or "").strip()
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content=text))])

        def _stream(self, messages, stop=None, run_manager=None, **kwargs):
            with requests.post(f"{self.base_url}/chat/completions", json=self._payload(messages, True),
                               headers={"Authorization": f"Bearer {os.getenv('LM_STUDIO_API_KEY') or os.getenv('AI_PROVIDER_LM_STUDIO_API_KEY', 'sk-lmstudio')}"},
                               timeout=self.timeout, stream=True) as r:
                r.raise_for_status()
                in_think = False
                for line in r.iter_lines(decode_unicode=True):
                    if not line or not line.startswith("data:") or line.strip() == "data: [DONE]":
                        continue
                    delta = json.loads(line[5:]).get("choices", [{}])[0].get("delta", {}).get("content") or ""
                    if "<think>" in delta:
                        in_think = True
                    if not in_think and delta:
                        yield ChatGenerationChunk(message=AIMessageChunk(content=delta))
                    if "</think>" in delta:
                        in_think = False

    model = os.getenv("LM_STUDIO_MODEL") or os.getenv("AI_PROVIDER_LM_STUDIO_MODEL", "qwen3-8b")
    return LMStudioChat(base_url=_lm_studio_url(), model=model)


def get_llm():
    """Return the chat model: local LM Studio when configured (unless LLM_PROVIDER=gemini), else Gemini. Cached."""
    global _cached_llm
    if _cached_llm is not None:
        return _cached_llm

    _load_langchain_without_torch()
    provider = os.getenv("LLM_PROVIDER", "").lower()
    if provider == "lmstudio" or (provider != "gemini" and _lm_studio_url()):
        _cached_llm = _make_lm_studio_chat()
        logger.info(f"Using LM Studio model at {_lm_studio_url()}")
        return _cached_llm

    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is not set — the chatbot has no LLM backend configured.")

    from langchain_google_genai import ChatGoogleGenerativeAI
    _cached_llm = ChatGoogleGenerativeAI(model=GEMINI_MODEL, google_api_key=GEMINI_API_KEY)
    logger.info(f"Using Gemini model: {GEMINI_MODEL}")

    return _cached_llm


def reset_llm_cache():
    """Force re-detection of LLM on next call (useful in tests)."""
    global _cached_llm
    _cached_llm = None


def invoke_with_retry(llm, prompt: str, max_attempts: int = 3, base_delay: float = 1.0):
    """llm.invoke() with bounded exponential backoff. A transient Gemini hiccup previously
    propagated straight to a 500 (/chat) or an SSE error event (/chat/stream) with no retry
    — this bounds that to `max_attempts` tries before giving up."""
    last_err: Exception | None = None
    for attempt in range(max_attempts):
        try:
            return llm.invoke(prompt)
        except Exception as e:
            last_err = e
            if attempt < max_attempts - 1:
                delay = base_delay * (2 ** attempt)
                logger.warning(f"LLM invoke failed (attempt {attempt + 1}/{max_attempts}), retrying in {delay:.1f}s: {e}")
                time.sleep(delay)
    logger.error(f"LLM invoke failed after {max_attempts} attempts: {last_err}")
    raise last_err
