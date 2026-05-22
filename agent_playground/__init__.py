"""Agent Playground public API."""

__version__ = "0.1.1"

from agent_playground.agents.base import Agent, Run
from agent_playground.models.base import ModelAdapter, ModelResponse
from agent_playground.models.fake import FakeModelAdapter
from agent_playground.models.openai_compatible import (
    OpenAICompatibleModelAdapter,
    OpenAICompatibleModelError,
    QwenModelAdapter,
)
from agent_playground.models.providers import (
    ProviderConfigError,
    create_model_from_provider,
    load_provider_config,
    resolve_provider_model,
    validate_provider_config,
)
from agent_playground.sandbox.base import Sandbox, SandboxResult
from agent_playground.sandbox.docker import DockerSandbox
from agent_playground.sandbox.subprocess import SubprocessSandbox
from agent_playground.teams import ReviewTeam, ReviewTeamRun
from agent_playground.tools.base import Tool, ToolResult
from agent_playground.tools.python import PythonTool
from agent_playground.trace.events import Trace, ToolCallTrace
from agent_playground.trace.html import export_trace_html, render_trace_html

__all__ = [
    "Agent",
    "DockerSandbox",
    "FakeModelAdapter",
    "ModelAdapter",
    "ModelResponse",
    "OpenAICompatibleModelAdapter",
    "OpenAICompatibleModelError",
    "ProviderConfigError",
    "PythonTool",
    "QwenModelAdapter",
    "ReviewTeam",
    "ReviewTeamRun",
    "Run",
    "Sandbox",
    "SandboxResult",
    "SubprocessSandbox",
    "Tool",
    "ToolCallTrace",
    "ToolResult",
    "Trace",
    "__version__",
    "create_model_from_provider",
    "export_trace_html",
    "load_provider_config",
    "render_trace_html",
    "resolve_provider_model",
    "validate_provider_config",
]
