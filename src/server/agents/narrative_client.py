import os
import re
import sys

import requests

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
# 2026-09-20: gemini-2.0-flash RETIRED by Google (404 on every call) -> gemini-3.6-flash
# per the API's own replacement recommendation (same fix as geminiService.ts).
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.6-flash")

_cached_llm = None
_THINK = re.compile(r"<think>.*?</think>", re.S)


def _lm_studio_url() -> str:
    return (os.environ.get("LM_STUDIO_BASE_URL") or os.environ.get("AI_PROVIDER_LM_STUDIO_BASE_URL", "")).rstrip("/")


def _use_lm_studio() -> bool:
    """Local LM Studio whenever it is configured; Gemini only when LLM_PROVIDER=gemini says so
    or no LM Studio URL exists (same rule as chatbot/llm.py and aiService.ts)."""
    return os.environ.get("LLM_PROVIDER", "").lower() != "gemini" and bool(_lm_studio_url())


def _lm_studio_narrative(prompt: str) -> str:
    # 600 s: the first request after boot makes LM Studio load the model into memory.
    r = requests.post(
        f"{_lm_studio_url()}/chat/completions",
        headers={"Authorization": f"Bearer {os.environ.get('LM_STUDIO_API_KEY') or os.environ.get('AI_PROVIDER_LM_STUDIO_API_KEY', 'sk-lmstudio')}"},
        json={
            "model": os.environ.get("LM_STUDIO_MODEL") or os.environ.get("AI_PROVIDER_LM_STUDIO_MODEL", ""),
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.3,
            "max_tokens": 700,
        },
        timeout=600,
    )
    r.raise_for_status()
    return _THINK.sub("", r.json()["choices"][0]["message"]["content"]).strip()


def _get_llm():
    global _cached_llm
    if _cached_llm is None:
        from langchain_google_genai import ChatGoogleGenerativeAI
        _cached_llm = ChatGoogleGenerativeAI(model=GEMINI_MODEL, google_api_key=GEMINI_API_KEY)
    return _cached_llm


def get_narrative(prompt: str) -> str:
    """Call the local LM Studio model (Gemini only when LM Studio is not configured or
    LLM_PROVIDER=gemini) and return generated text. Returns a fallback string on any error (no
    backend configured, network failure, etc.) -- callers (auditor_agent.py, strategist_agent.py,
    optimizer_agent.py, data_scientist_agent.py) treat the narrative as best-effort prose over
    numbers they've already computed, not something to crash the run over."""
    try:
        if _use_lm_studio():
            return _lm_studio_narrative(prompt)
        if not GEMINI_API_KEY:
            raise RuntimeError("no LLM backend: set LM_STUDIO_BASE_URL (or GEMINI_API_KEY)")
        resp = _get_llm().invoke(prompt)
        return str(getattr(resp, "content", resp)).strip()
    except Exception as exc:
        # stderr, not stdout: pythonRunner only inspects stderr, so a stdout-only degradation
        # message is invisible to the one thing that would surface it (recurring-bugs.md's
        # "degraded-read print() to stdout" class, which is otherwise statically checked).
        # This was not hypothetical -- measured 2026-09-05, 54 of 230 agent_audit_reports,
        # 23 of 88 agent_optimizer_reports and 30 of 95 agent_data_scientist_reports carry a
        # placeholder narrative instead of real prose, and nothing ever reported it because the
        # jobs correctly exit 0 (the narrative is best-effort over numbers already computed).
        print(f"[NARRATIVE] Narrative unavailable: {exc}", file=sys.stderr)
        return f"[Narrative unavailable: {exc}]"
