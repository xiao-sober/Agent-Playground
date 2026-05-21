from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

from agent_playground.models.openai_compatible import OpenAICompatibleModelAdapter

DEFAULT_PROVIDER_CONFIG_PATH = Path("config/providers.local.json")


class ProviderConfigError(ValueError):
    """Raised when provider configuration cannot be loaded or used."""


def load_provider_config(
    provider: str,
    *,
    config_path: str | Path = DEFAULT_PROVIDER_CONFIG_PATH,
) -> dict[str, Any]:
    """Load one provider entry from a JSON provider config file."""

    path = Path(config_path)
    if not path.exists():
        raise ProviderConfigError(f"Provider config file does not exist: {path}")

    data = json.loads(path.read_text(encoding="utf-8-sig"))
    providers = data.get("providers")
    if not isinstance(providers, Mapping):
        raise ProviderConfigError("Provider config must contain a 'providers' object.")

    provider_config = providers.get(provider)
    if not isinstance(provider_config, Mapping):
        raise ProviderConfigError(f"Provider not found in config: {provider}")

    return dict(provider_config)


def create_model_from_provider(
    provider: str,
    *,
    model: str | None = None,
    model_alias: str | None = None,
    config_path: str | Path = DEFAULT_PROVIDER_CONFIG_PATH,
    temperature: float | None = 0.2,
    max_tokens: int | None = None,
    response_format: dict[str, str] | None = None,
    timeout_seconds: float = 60.0,
    extra_body: Mapping[str, Any] | None = None,
) -> OpenAICompatibleModelAdapter:
    """Create a model adapter from a provider config entry."""

    provider_config = load_provider_config(provider, config_path=config_path)
    validate_provider_config(provider, provider_config, config_path=config_path)
    resolved_model = resolve_provider_model(provider, provider_config, model, model_alias)
    api_key = _optional_secret(provider_config.get("api_key"))
    if api_key is None:
        raise ProviderConfigError(
            f"Provider {provider!r} requires api_key in {Path(config_path)}."
        )

    return OpenAICompatibleModelAdapter(
        provider=_optional_str(provider_config.get("name")) or provider,
        model=resolved_model,
        base_url=str(provider_config["base_url"]),
        api_key=api_key,
        temperature=temperature,
        max_tokens=max_tokens,
        response_format=response_format,
        timeout_seconds=timeout_seconds,
        extra_body=extra_body,
    )


def validate_provider_config(
    provider: str,
    provider_config: Mapping[str, Any],
    *,
    config_path: str | Path = DEFAULT_PROVIDER_CONFIG_PATH,
) -> None:
    api_type = str(provider_config.get("api_type", "")).lower()
    if api_type not in {"openai", "openai-compatible", "openai_compatible"}:
        raise ProviderConfigError(
            f"Provider {provider!r} has unsupported api_type: {provider_config.get('api_type')!r}."
        )

    base_url = provider_config.get("base_url")
    if not isinstance(base_url, str) or not base_url.strip():
        raise ProviderConfigError(f"Provider {provider!r} requires a non-empty base_url.")
    if not base_url.startswith(("http://", "https://")):
        raise ProviderConfigError(f"Provider {provider!r} base_url must start with http:// or https://.")

    api_key = _optional_secret(provider_config.get("api_key"))
    if api_key is None:
        raise ProviderConfigError(
            f"Provider {provider!r} requires api_key in {Path(config_path)}."
        )

    models = provider_config.get("models")
    if models is not None:
        if not isinstance(models, Mapping):
            raise ProviderConfigError(f"Provider {provider!r} models must be an object.")
        invalid = [key for key, value in models.items() if not _optional_str(value)]
        if invalid:
            raise ProviderConfigError(
                f"Provider {provider!r} has invalid model aliases: {', '.join(map(str, invalid))}."
            )


def resolve_provider_model(
    provider: str,
    provider_config: Mapping[str, Any],
    model: str | None = None,
    model_alias: str | None = None,
) -> str:
    """Resolve an explicit model name or a configured provider model alias."""

    explicit_model = _optional_str(model)
    if explicit_model is not None:
        return explicit_model

    models = provider_config.get("models")
    if model_alias is not None:
        if not isinstance(models, Mapping):
            raise ProviderConfigError(
                f"Provider {provider!r} does not define a 'models' object."
            )
        aliased_model = _optional_str(models.get(model_alias))
        if aliased_model is None:
            raise ProviderConfigError(
                f"Provider {provider!r} does not define model alias {model_alias!r}."
            )
        return aliased_model

    default_model = _optional_str(provider_config.get("default_model"))
    if default_model is not None:
        return default_model

    if isinstance(models, Mapping):
        default_alias_model = _optional_str(models.get("default"))
        if default_alias_model is not None:
            return default_alias_model

    raise ProviderConfigError(
        f"Provider {provider!r} requires a model name, model_alias, default_model, "
        "or models.default."
    )


def _optional_str(value: object) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def _optional_secret(value: object) -> str | None:
    secret = _optional_str(value)
    if secret is None:
        return None
    if secret.startswith("replace-with-"):
        return None
    return secret
