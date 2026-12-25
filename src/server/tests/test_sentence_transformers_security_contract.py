"""Keep the local model-code trust boundary enforced across package upgrades."""

from pathlib import Path

import pytest
from sentence_transformers.util.misc import import_module_class


def test_local_custom_model_code_requires_explicit_trust(tmp_path: Path) -> None:
    # 5.6.x only warned and tried to load local custom code despite this false flag.
    with pytest.raises(ValueError, match="trust_remote_code=True"):
        import_module_class(
            "modeling_untrusted.Custom",
            str(tmp_path),
            trust_remote_code=False,
        )


def test_transformers_is_past_the_serve_model_pin_advisory() -> None:
    # GHSA-p9cj-vqc4-6qf6: `transformers serve` before 5.25.0 loads any model a client names.
    from importlib.metadata import version

    from packaging.version import Version

    assert Version(version("transformers")) >= Version("5.25.0")


def test_no_code_reaches_lightgbm_shap_prediction() -> None:
    # GHSA-fhjh-xqqj-cjf5 has no fixed release (<= 4.7.0). A crafted model file writes out of bounds only
    # while LightGBM computes SHAP contributions, so nothing here may ask for them.
    root = Path(__file__).resolve().parents[3]
    files = [p for d in ("src/server", "scripts", "backend-python/app", "bharat_alpha/src") for p in (root / d).rglob("*.py")]
    assert len(files) > 500
    banned = ("pred_" + "contrib", "import " + "shap", "from " + "shap", "Tree" + "Explainer")
    hits = [
        f"{p.relative_to(root)}: {word}"
        for p in files
        for word in banned
        if word in p.read_text(encoding="utf-8", errors="replace")
    ]
    assert hits == []
