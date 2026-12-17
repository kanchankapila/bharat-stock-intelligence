"""reel_to_strategy asks the local LM Studio model for code, not Gemini, when LM Studio is configured."""
import pytest

import reel_to_strategy as r


class _Resp:
    def raise_for_status(self):
        pass

    def json(self):
        return {"choices": [{"message": {"content": "```python\nimport pandas as pd\n```"}}]}


def test_code_comes_from_lm_studio_even_with_a_gemini_key(monkeypatch):
    monkeypatch.setenv("LM_STUDIO_BASE_URL", "http://localhost:1234/v1")
    monkeypatch.setenv("LM_STUDIO_MODEL", "qwen/qwen3-4b-2507")
    seen = {}

    def _post(url, headers=None, json=None, timeout=None):
        seen["url"], seen["model"] = url, json["model"]
        return _Resp()

    monkeypatch.setattr(r.requests, "post", _post)
    assert r.generate_python_strategy("buy the dip", "some-gemini-key") == "import pandas as pd"
    assert seen == {"url": "http://localhost:1234/v1/chat/completions", "model": "qwen/qwen3-4b-2507"}


def test_no_backend_configured_is_refused(monkeypatch):
    for k in ("LM_STUDIO_BASE_URL", "AI_PROVIDER_LM_STUDIO_BASE_URL"):
        monkeypatch.delenv(k, raising=False)
    with pytest.raises(ValueError):
        r.generate_python_strategy("x", "")
