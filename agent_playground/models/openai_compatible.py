from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Mapping, Sequence

from agent_playground.models.base import Message, ModelInput, ModelResponse


class OpenAICompatibleModelError(RuntimeError):
    """Raised when an OpenAI-compatible model request fails."""


class OpenAICompatibleModelAdapter:
    """Small REST adapter for OpenAI-compatible chat completion APIs.

    Secrets are passed explicitly and are never included in trace metadata.
    """

    def __init__(
        self,
        *,
        model: str,
        base_url: str,
        api_key: str,
        temperature: float | None = 0.2,
        max_tokens: int | None = None,
        response_format: dict[str, str] | None = None,
        timeout_seconds: float = 60.0,
        extra_body: Mapping[str, Any] | None = None,
        provider: str = "openai-compatible",
    ) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self._api_key = api_key
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.response_format = response_format
        self.timeout_seconds = timeout_seconds
        self.extra_body = dict(extra_body or {})
        self.provider = provider

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}(model={self.model!r}, "
            f"base_url={self.base_url!r})"
        )

    def describe(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "model": self.model,
            "base_url": self.base_url,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "response_format": self.response_format,
            "extra_body_keys": sorted(self.extra_body.keys()),
        }

    def generate(
        self,
        task: ModelInput,
        *,
        tools: Sequence[Mapping[str, Any]] | None = None,
    ) -> ModelResponse:
        api_key = self._resolve_api_key()
        payload = self._build_payload(task, tools=tools)
        request = urllib.request.Request(
            url=f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                response_data = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise OpenAICompatibleModelError(
                f"Model request failed with HTTP {exc.code}: {body}"
            ) from exc
        except urllib.error.URLError as exc:
            raise OpenAICompatibleModelError(f"Model request failed: {exc.reason}") from exc
        except TimeoutError as exc:
            raise OpenAICompatibleModelError(
                f"Model request timed out after {self.timeout_seconds} seconds."
            ) from exc

        content = self._extract_content(response_data)
        return ModelResponse(
            text=content,
            metadata={
                "provider": self.provider,
                "model": response_data.get("model", self.model),
                "id": response_data.get("id"),
                "usage": response_data.get("usage"),
                "finish_reason": self._extract_finish_reason(response_data),
            },
        )

    def _resolve_api_key(self) -> str:
        if not self._api_key:
            raise OpenAICompatibleModelError(
                f"Missing api_key for {type(self).__name__}."
            )
        return self._api_key

    def _build_payload(
        self,
        task: ModelInput,
        *,
        tools: Sequence[Mapping[str, Any]] | None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": self._build_messages(task),
        }
        if self.temperature is not None:
            payload["temperature"] = self.temperature
        if self.max_tokens is not None:
            payload["max_tokens"] = self.max_tokens
        if self.response_format is not None:
            payload["response_format"] = self.response_format
        payload.update(self.extra_body)
        return payload

    @staticmethod
    def _build_messages(task: ModelInput) -> list[dict[str, str]]:
        if isinstance(task, str):
            return [{"role": "user", "content": task}]

        messages: list[dict[str, str]] = []
        for message in task:
            role = message.get("role")
            content = message.get("content")
            if role not in {"system", "user", "assistant", "tool"}:
                raise ValueError(f"Unsupported message role: {role!r}")
            if content is None:
                raise ValueError("Message content is required.")
            messages.append({"role": role, "content": str(content)})
        if not messages:
            raise ValueError("At least one message is required.")
        return messages

    @staticmethod
    def _extract_content(response_data: Mapping[str, Any]) -> str:
        try:
            content = response_data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise OpenAICompatibleModelError(
                f"Unexpected model response shape: {response_data}"
            ) from exc

        if isinstance(content, str):
            return content
        return json.dumps(content, ensure_ascii=False)

    @staticmethod
    def _extract_finish_reason(response_data: Mapping[str, Any]) -> str | None:
        try:
            finish_reason = response_data["choices"][0].get("finish_reason")
        except (KeyError, IndexError, TypeError):
            return None
        return str(finish_reason) if finish_reason is not None else None


class QwenModelAdapter(OpenAICompatibleModelAdapter):
    """Qwen Cloud / DashScope adapter using the OpenAI-compatible endpoint."""

    def __init__(
        self,
        *,
        model: str = "qwen3.6-plus",
        base_url: str = "https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
        api_key: str,
        temperature: float | None = 0.2,
        max_tokens: int | None = None,
        response_format: dict[str, str] | None = None,
        timeout_seconds: float = 60.0,
        extra_body: Mapping[str, Any] | None = None,
    ) -> None:
        super().__init__(
            model=model,
            base_url=base_url,
            api_key=api_key,
            temperature=temperature,
            max_tokens=max_tokens,
            response_format=response_format,
            timeout_seconds=timeout_seconds,
            extra_body=extra_body,
            provider="qwen",
        )
