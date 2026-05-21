from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class SandboxResult:
    stdout: str
    stderr: str
    exit_code: int | None
    elapsed_seconds: float
    error: str | None = None
    artifacts: list[str] = field(default_factory=list)


class Sandbox(Protocol):
    """Interface for Python execution sandboxes."""

    def run_python(self, code: str) -> SandboxResult:
        """Run Python code in an isolated environment for local experimentation."""
        ...
