"""The chatbot falls back to local LM Studio when no Gemini key is set (AF-20261202-04)."""
import importlib
import json
import os
import subprocess
import sys

import pytest
from langchain_core.messages import HumanMessage

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src", "server", "chatbot"))


def _load(monkeypatch, **env):
    for k in ("GEMINI_API_KEY", "LLM_PROVIDER",
              "LM_STUDIO_BASE_URL", "LM_STUDIO_MODEL", "LM_STUDIO_API_KEY",
              "AI_PROVIDER_LM_STUDIO_BASE_URL", "AI_PROVIDER_LM_STUDIO_MODEL", "AI_PROVIDER_LM_STUDIO_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    import llm
    return importlib.reload(llm)


def test_no_gemini_key_and_no_lm_studio_still_raises(monkeypatch):
    llm = _load(monkeypatch)
    with pytest.raises(RuntimeError):
        llm.get_llm()


def test_lm_studio_wins_over_a_gemini_key_unless_llm_provider_says_gemini(monkeypatch):
    llm = _load(monkeypatch, GEMINI_API_KEY="k", LM_STUDIO_BASE_URL="http://localhost:1234/v1")
    assert type(llm.get_llm()).__name__ == "LMStudioChat"


def test_llm_provider_gemini_still_selects_gemini(monkeypatch):
    llm = _load(monkeypatch, GEMINI_API_KEY="k", LLM_PROVIDER="gemini", LM_STUDIO_BASE_URL="http://localhost:1234/v1")
    assert type(llm.get_llm()).__name__ != "LMStudioChat"


def test_lm_studio_used_when_gemini_key_missing(monkeypatch):
    llm = _load(monkeypatch, LM_STUDIO_BASE_URL="http://localhost:1234/v1")
    assert type(llm.get_llm()).__name__ == "LMStudioChat"


def test_existing_ai_provider_lm_studio_settings_are_used(monkeypatch):
    llm = _load(
        monkeypatch,
        AI_PROVIDER_LM_STUDIO_BASE_URL="http://localhost:1234/v1",
        AI_PROVIDER_LM_STUDIO_MODEL="qwen/qwen3.8-27b",
        AI_PROVIDER_LM_STUDIO_API_KEY="local-test-key",
    )
    model = llm.get_llm()
    assert model.base_url == "http://localhost:1234/v1"
    assert model.model == "qwen/qwen3.8-27b"


def test_invoke_posts_openai_payload_and_strips_think(monkeypatch):
    llm = _load(monkeypatch, LM_STUDIO_BASE_URL="http://localhost:1234/v1")
    seen = {}

    class Resp:
        status_code = 200
        text = ""

        def raise_for_status(self):
            pass

        def json(self):
            return {"choices": [{"message": {"content": "<think>hmm</think>answer"}}]}

    def fake_post(url, json=None, **kw):
        seen["url"], seen["body"] = url, json
        return Resp()

    monkeypatch.setattr(llm.requests, "post", fake_post)
    out = llm.get_llm().invoke([HumanMessage(content="hi")])
    assert out.content == "answer"
    assert seen["url"] == "http://localhost:1234/v1/chat/completions"
    assert seen["body"]["messages"] == [{"role": "user", "content": "hi"}]


def test_unreachable_lm_studio_raises_for_retry(monkeypatch):
    llm = _load(monkeypatch, LM_STUDIO_BASE_URL="http://localhost:1234/v1")

    def boom(*a, **k):
        raise ConnectionError("LM Studio is not running")

    monkeypatch.setattr(llm.requests, "post", boom)
    with pytest.raises(ConnectionError):
        llm.get_llm().invoke("hi")


def test_stream_yields_tokens_and_skips_think(monkeypatch):
    llm = _load(monkeypatch, LM_STUDIO_BASE_URL="http://localhost:1234/v1")
    chunks = ["<think>", "plan", "</think>", "Hel", "lo"]
    lines = ["data: " + json.dumps({"choices": [{"delta": {"content": c}}]}) for c in chunks] + ["data: [DONE]"]

    class Resp:
        def raise_for_status(self):
            pass

        def iter_lines(self, decode_unicode=True):
            return iter(lines)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(llm.requests, "post", lambda *a, **k: Resp())
    assert "".join(c.content for c in llm.get_llm().stream("hi")) == "Hello"


def test_building_the_local_model_does_not_load_torch():
    """langchain_core tries `import transformers` for a GPT-2 token counter nobody here calls, and that
    drags in torch: +886 MB held for the chatbot's whole life (measured 2026-12-24)."""
    code = ("import sys, llm; llm.get_llm(); "
            "print('torch' in sys.modules, sys.modules.get('transformers', 'absent'))")
    chatbot = os.path.join(os.path.dirname(__file__), "..", "..", "src", "server", "chatbot")
    env = {**os.environ, "PYTHONPATH": os.path.abspath(chatbot), "LLM_PROVIDER": "lmstudio",
           "LM_STUDIO_BASE_URL": "http://127.0.0.1:9/v1"}
    out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr
    assert out.stdout.split() == ["False", "absent"]
