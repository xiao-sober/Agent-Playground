from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


LOCAL_EXPERIMENTATION_NOTE = (
    "isolated for local experimentation; not a production-grade security sandbox"
)


@dataclass(frozen=True)
class SandboxResult:
    stdout: str
    stderr: str
    exit_code: int | None
    elapsed_seconds: float
    error: str | None = None
    artifacts: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


class Sandbox(Protocol):
    """Interface for Python execution sandboxes."""

    def describe(self) -> dict[str, Any]:
        """Return non-secret sandbox policy metadata for tool prompts and traces."""
        ...

    def run_python(self, code: str) -> SandboxResult:
        """Run Python code in an isolated environment for local experimentation."""
        ...
