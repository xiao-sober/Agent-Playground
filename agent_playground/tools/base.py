from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Protocol


@dataclass(frozen=True)
class ToolResult:
    output: str
    stdout: str = ""
    stderr: str = ""
    exit_code: int | None = None
    elapsed_seconds: float = 0.0
    error: str | None = None
    artifacts: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


class Tool(Protocol):
    name: str
    description: str
    input_schema: dict[str, Any]

    def describe(self) -> dict[str, Any]:
        """Return tool metadata suitable for model prompts and traces."""
        ...

    def run(self, tool_input: Mapping[str, Any]) -> ToolResult:
        """Run the tool and return a structured result."""
        ...
