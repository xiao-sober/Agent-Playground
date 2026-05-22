from __future__ import annotations

from typing import Any, Mapping

from agent_playground.sandbox.base import Sandbox
from agent_playground.sandbox.subprocess import SubprocessSandbox
from agent_playground.tools.base import ToolResult


class PythonTool:
    name = "python"
    description = "Run Python code in an isolated sandbox workspace for local experimentation."
    input_schema = {
        "type": "object",
        "properties": {
            "code": {
                "type": "string",
                "description": "Python code to run in the sandbox workspace.",
            }
        },
        "required": ["code"],
    }

    def __init__(self, sandbox: Sandbox | None = None) -> None:
        self.sandbox = sandbox or SubprocessSandbox()

    def describe(self) -> dict[str, object]:
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
            "sandbox": _sandbox_metadata(self.sandbox),
        }

    def run(self, tool_input: Mapping[str, Any]) -> ToolResult:
        code = tool_input.get("code")
        if not isinstance(code, str) or not code.strip():
            raise ValueError("PythonTool requires a non-empty 'code' string.")

        result = self.sandbox.run_python(code)
        output = result.stdout if result.stdout else result.stderr
        if result.error:
            output = result.error if not output else f"{output}\n{result.error}"

        return ToolResult(
            output=output,
            stdout=result.stdout,
            stderr=result.stderr,
            exit_code=result.exit_code,
            elapsed_seconds=result.elapsed_seconds,
            error=result.error,
            artifacts=result.artifacts,
            metadata=result.metadata or _sandbox_metadata(self.sandbox),
        )


def _sandbox_metadata(sandbox: Sandbox) -> dict[str, Any]:
    describe = getattr(sandbox, "describe", None)
    if not callable(describe):
        return {}
    metadata = describe()
    return dict(metadata) if isinstance(metadata, Mapping) else {}
