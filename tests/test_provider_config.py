import json

import pytest

from agent_playground import (
    ProviderConfigError,
    create_model_from_provider,
    load_provider_config,
    resolve_provider_model,
)


def test_load_provider_config_reads_named_provider(tmp_path):
    path = tmp_path / "providers.json"
    path.write_text(
        json.dumps(
            {
                "providers": {
                    "bailian": {
                        "name": "bailian",
                        "api_type": "openai",
                        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
                        "api_key": "local-test-key",
                        "models": {
                            "default": "qwen3.6-plus",
                            "generator": "qwen3.6-plus",
                        },
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    config = load_provider_config("bailian", config_path=path)

    assert config["name"] == "bailian"
    assert config["api_type"] == "openai"


def test_create_model_from_provider_uses_configured_base_url_and_secret(tmp_path):
    path = tmp_path / "providers.json"
    path.write_text(
        json.dumps(
            {
                "providers": {
                    "bailian": {
                        "name": "bailian",
                        "api_type": "openai",
                        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
                        "api_key": "local-test-key",
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    model = create_model_from_provider(
        "bailian",
        model="qwen3.6-plus",
        config_path=path,
        temperature=0,
    )

    assert model.model == "qwen3.6-plus"
    assert model.base_url == "https://dashscope.aliyuncs.com/compatible-mode/v1"
    assert model.provider == "bailian"
    assert model.temperature == 0
    assert "api_key" not in model.describe()


def test_create_model_from_provider_resolves_model_alias(tmp_path):
    path = tmp_path / "providers.json"
    path.write_text(
        json.dumps(
            {
                "providers": {
                    "bailian": {
                        "name": "bailian",
                        "api_type": "openai",
                        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
                        "api_key": "local-test-key",
                        "models": {
                            "generator": "qwen3.6-plus",
                            "reviewer": "qwen3.6-plus",
                        },
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    model = create_model_from_provider(
        "bailian",
        model_alias="reviewer",
        config_path=path,
    )

    assert model.model == "qwen3.6-plus"


def test_create_model_from_provider_requires_api_key(tmp_path):
    path = tmp_path / "providers.json"
    path.write_text(
        json.dumps(
            {
                "providers": {
                    "bailian": {
                        "name": "bailian",
                        "api_type": "openai",
                        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
                        "models": {"default": "qwen3.6-plus"},
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ProviderConfigError, match="requires api_key"):
        create_model_from_provider("bailian", config_path=path)


def test_create_model_from_provider_rejects_invalid_base_url(tmp_path):
    path = tmp_path / "providers.json"
    path.write_text(
        json.dumps(
            {
                "providers": {
                    "bailian": {
                        "name": "bailian",
                        "api_type": "openai",
                        "base_url": "dashscope.aliyuncs.com/compatible-mode/v1",
                        "api_key": "local-test-key",
                        "models": {"default": "qwen3.6-plus"},
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ProviderConfigError, match="base_url must start"):
        create_model_from_provider("bailian", config_path=path)


def test_create_model_from_provider_rejects_invalid_models_object(tmp_path):
    path = tmp_path / "providers.json"
    path.write_text(
        json.dumps(
            {
                "providers": {
                    "bailian": {
                        "name": "bailian",
                        "api_type": "openai",
                        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
                        "api_key": "local-test-key",
                        "models": {"default": ""},
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ProviderConfigError, match="invalid model aliases"):
        create_model_from_provider("bailian", config_path=path)


def test_resolve_provider_model_prefers_explicit_model():
    resolved = resolve_provider_model(
        "bailian",
        {"models": {"reviewer": "configured-model"}},
        model="explicit-model",
        model_alias="reviewer",
    )

    assert resolved == "explicit-model"


def test_resolve_provider_model_requires_known_alias():
    with pytest.raises(ProviderConfigError, match="does not define model alias"):
        resolve_provider_model(
            "bailian",
            {"models": {"generator": "qwen3.6-plus"}},
            model=None,
            model_alias="reviewer",
        )
