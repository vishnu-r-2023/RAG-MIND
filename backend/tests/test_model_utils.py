from __future__ import annotations

from app.utils.model_utils import is_cloud_model, model_mode


def test_is_cloud_model():
    assert is_cloud_model("nemotron-3-super:cloud") is True
    assert is_cloud_model("glm-5.2:cloud") is True
    assert is_cloud_model("kimi-k2.7-code:cloud") is True
    assert is_cloud_model("minimax-m3:cloud") is True
    assert is_cloud_model("llama3.1") is False
    assert is_cloud_model("gemma4") is False
    assert is_cloud_model("") is False
    assert is_cloud_model(None) is False


def test_model_mode():
    assert model_mode("nemotron-3-super:cloud") == "cloud"
    assert model_mode("llama3.1") == "local"
    assert model_mode("") == "local"
