from __future__ import annotations

from typing import Any, Mapping, Sequence

from agent_playground.models.base import ModelInput, ModelResponse


class FakeModelAdapter:
    """Deterministic model adapter for examples and tests."""

    def __init__(self, responses: str | Sequence[str]) -> None:
        if isinstance(responses, str):
            self._responses = [responses]
        else:
            self._responses = list(responses)
        if not self._responses:
            raise ValueError("FakeModelAdapter requires at least one response.")

        self.requests: list[dict[str, object]] = []

    def generate(
        self,
        task: ModelInput,
        *,
        tools: Sequence[Mapping[str, Any]] | None = None,
    ) -> ModelResponse:
        request_index = len(self.requests)
        self.requests.append(
            {
                "task": task,
                "tools": list(tools or []),
            }
        )

        response_index = min(request_index, len(self._responses) - 1)
        return ModelResponse(
            text=self._responses[response_index],
            metadata={
                "adapter": "fake",
                "request_index": request_index,
            },
        )
