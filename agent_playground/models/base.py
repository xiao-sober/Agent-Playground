from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Protocol, Sequence

Message = Mapping[str, str]
ModelInput = str | Sequence[Message]


@dataclass(frozen=True)
class ModelResponse:
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)


class ModelAdapter(Protocol):
    """Small interface all model adapters must satisfy."""

    def generate(
        self,
        task: ModelInput,
        *,
        tools: Sequence[Mapping[str, Any]] | None = None,
    ) -> ModelResponse:
        """Return model text for one task."""
        ...
