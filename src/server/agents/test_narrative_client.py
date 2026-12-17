"""
Pins get_narrative()'s error-degradation contract: on any failure it returns a placeholder
string, never raises. auditor_agent.py/strategist_agent.py/optimizer_agent.py/
data_scientist_agent.py all treat the narrative as best-effort prose over numbers they've
already computed -- a raised exception here would kill the whole agent run over cosmetic text.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

import narrative_client


def test_missing_api_key_degrades_to_placeholder_string(monkeypatch):
    monkeypatch.setattr(narrative_client, "_use_lm_studio", lambda: False)
    monkeypatch.setattr(narrative_client, "GEMINI_API_KEY", "")
    result = narrative_client.get_narrative("test prompt")
    assert result.startswith("[Narrative unavailable:")


def test_llm_error_degrades_to_placeholder_string(monkeypatch):
    monkeypatch.setattr(narrative_client, "_use_lm_studio", lambda: False)
    monkeypatch.setattr(narrative_client, "GEMINI_API_KEY", "fake-key")

    class _Boom:
        def invoke(self, prompt):
            raise RuntimeError("network error")

    monkeypatch.setattr(narrative_client, "_get_llm", lambda: _Boom())
    result = narrative_client.get_narrative("test prompt")
    assert result.startswith("[Narrative unavailable:")


def test_successful_call_returns_stripped_content(monkeypatch):
    monkeypatch.setattr(narrative_client, "_use_lm_studio", lambda: False)
    monkeypatch.setattr(narrative_client, "GEMINI_API_KEY", "fake-key")

    class _Response:
        content = "  hello world  "

    class _Fake:
        def invoke(self, prompt):
            return _Response()

    monkeypatch.setattr(narrative_client, "_get_llm", lambda: _Fake())
    assert narrative_client.get_narrative("test prompt") == "hello world"


class _Resp:
    def __init__(self, text):
        self._t = text

    def raise_for_status(self):
        pass

    def json(self):
        return {"choices": [{"message": {"content": self._t}}]}


def _lm_env(monkeypatch):
    monkeypatch.setenv("LM_STUDIO_BASE_URL", "http://localhost:1234/v1")
    monkeypatch.setenv("LM_STUDIO_MODEL", "qwen/qwen3-4b-2507")
    monkeypatch.delenv("LLM_PROVIDER", raising=False)


def test_lm_studio_is_used_when_configured_even_if_a_gemini_key_exists(monkeypatch):
    _lm_env(monkeypatch)
    monkeypatch.setattr(narrative_client, "GEMINI_API_KEY", "fake-key")
    sent = {}

    def _post(url, headers=None, json=None, timeout=None):
        sent["url"], sent["model"] = url, json["model"]
        return _Resp("<think>plan</think>  Local prose.  ")

    monkeypatch.setattr(narrative_client.requests, "post", _post)
    monkeypatch.setattr(narrative_client, "_get_llm", lambda: (_ for _ in ()).throw(AssertionError("Gemini was called")))
    assert narrative_client.get_narrative("p") == "Local prose."
    assert sent == {"url": "http://localhost:1234/v1/chat/completions", "model": "qwen/qwen3-4b-2507"}


def test_lm_studio_failure_degrades_to_placeholder_string(monkeypatch):
    _lm_env(monkeypatch)

    def _post(*a, **k):
        raise ConnectionError("LM Studio is down")

    monkeypatch.setattr(narrative_client.requests, "post", _post)
    assert narrative_client.get_narrative("p").startswith("[Narrative unavailable:")


def test_llm_provider_gemini_overrides_lm_studio(monkeypatch):
    _lm_env(monkeypatch)
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    assert narrative_client._use_lm_studio() is False


def test_no_lm_studio_url_means_gemini_path(monkeypatch):
    for k in ("LM_STUDIO_BASE_URL", "AI_PROVIDER_LM_STUDIO_BASE_URL", "LLM_PROVIDER"):
        monkeypatch.delenv(k, raising=False)
    assert narrative_client._use_lm_studio() is False


if __name__ == "__main__":
    class _Monkeypatch:
        def setattr(self, obj, name, value):
            setattr(obj, name, value)

    mp = _Monkeypatch()
    test_missing_api_key_degrades_to_placeholder_string(mp)
    test_llm_error_degrades_to_placeholder_string(mp)
    test_successful_call_returns_stripped_content(mp)
    print("OK")
