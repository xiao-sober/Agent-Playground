from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

TRACE_SCHEMA_VERSION = "1.0"


class EventType:
    MODEL_CALL_STARTED = "model_call_started"
    MODEL_CALL_COMPLETED = "model_call_completed"
    TOOL_CALL_STARTED = "tool_call_started"
    TOOL_CALL_COMPLETED = "tool_call_completed"
    SANDBOX_EXECUTION_STARTED = "sandbox_execution_started"
    SANDBOX_EXECUTION_COMPLETED = "sandbox_execution_completed"
    AGENT_CALL_STARTED = "agent_call_started"
    AGENT_CALL_COMPLETED = "agent_call_completed"
    TEAM_STARTED = "team_started"
    ROUND_STARTED = "round_started"
    REVIEW_COMPLETED = "review_completed"
    REFINE_STARTED = "refine_started"
    ROUND_COMPLETED = "round_completed"
    TEAM_COMPLETED = "team_completed"
    TEAM_FAILED = "team_failed"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class ModelTrace:
    request_metadata: dict[str, Any]
    response_text: str
    response_metadata: dict[str, Any]
    agent_name: str | None = None
    team_name: str | None = None
    round: int | None = None
    role: str | None = None
    step_type: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "request_metadata": self.request_metadata,
            "response_text": self.response_text,
            "response_metadata": self.response_metadata,
            "agent_name": self.agent_name,
            "team_name": self.team_name,
            "round": self.round,
            "role": self.role,
            "step_type": self.step_type,
        }


@dataclass(frozen=True)
class ToolCallTrace:
    tool_name: str
    input: dict[str, Any]
    output: str
    stdout: str
    stderr: str
    exit_code: int | None
    elapsed_seconds: float
    error: str | None
    artifacts: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "tool_name": self.tool_name,
            "input": self.input,
            "output": self.output,
            "stdout": self.stdout,
            "stderr": self.stderr,
            "exit_code": self.exit_code,
            "elapsed_seconds": self.elapsed_seconds,
            "error": self.error,
            "artifacts": self.artifacts,
            "metadata": self.metadata,
        }


@dataclass(frozen=True)
class TraceEvent:
    event_id: str
    run_id: str
    timestamp: str
    type: str
    agent: str | None = None
    payload: dict[str, Any] = field(default_factory=dict)
    team: str | None = None
    round: int | None = None
    role: str | None = None
    step_type: str | None = None
    status: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "event_id": self.event_id,
            "run_id": self.run_id,
            "timestamp": self.timestamp,
            "type": self.type,
            "agent": self.agent,
            "team": self.team,
            "round": self.round,
            "role": self.role,
            "step_type": self.step_type,
            "status": self.status,
            "payload": self.payload,
        }


@dataclass(frozen=True)
class Trace:
    schema_version: str
    run_id: str
    task: str
    agent_name: str
    started_at: str
    ended_at: str | None = None
    team_name: str | None = None
    status: str | None = None
    model: ModelTrace | None = None
    model_calls: list[ModelTrace] = field(default_factory=list)
    tool_calls: list[ToolCallTrace] = field(default_factory=list)
    events: list[TraceEvent] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "run_id": self.run_id,
            "task": self.task,
            "agent_name": self.agent_name,
            "started_at": self.started_at,
            "ended_at": self.ended_at,
            "team_name": self.team_name,
            "status": self.status,
            "model": self.model.to_dict() if self.model else None,
            "model_calls": [model_call.to_dict() for model_call in self.model_calls],
            "tool_calls": [tool_call.to_dict() for tool_call in self.tool_calls],
            "events": [event.to_dict() for event in self.events],
            "errors": self.errors,
        }

    def export_json(self, path: str | Path) -> Path:
        from agent_playground.trace.export import export_trace

        return export_trace(self, path)

    def format_timeline(self) -> str:
        from agent_playground.trace.viewer import format_timeline

        return format_timeline(self)

    def print_timeline(self) -> None:
        print(self.format_timeline())
