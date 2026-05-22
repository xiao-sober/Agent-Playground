from __future__ import annotations

import uuid
from typing import Any

from agent_playground.tools.base import ToolResult
from agent_playground.trace.events import (
    TRACE_SCHEMA_VERSION,
    ModelTrace,
    ToolCallTrace,
    Trace,
    TraceEvent,
    utc_now_iso,
)


class TraceRecorder:
    """Small helper for building immutable Trace objects."""

    def __init__(
        self,
        *,
        run_id: str,
        task: str,
        agent_name: str,
        team_name: str | None = None,
    ) -> None:
        self.run_id = run_id
        self.task = task
        self.agent_name = agent_name
        self.team_name = team_name
        self.started_at = utc_now_iso()
        self.status: str | None = None
        self._model_request_metadata: dict[str, Any] = {}
        self._model_context: dict[str, Any] = {}
        self._model_response_text = ""
        self._model_response_metadata: dict[str, Any] = {}
        self._model_calls: list[ModelTrace] = []
        self._tool_calls: list[ToolCallTrace] = []
        self._events: list[TraceEvent] = []
        self._errors: list[str] = []

    def record_model_request(
        self,
        metadata: dict[str, Any],
        *,
        agent_name: str | None = None,
        team_name: str | None = None,
        round: int | None = None,
        role: str | None = None,
        step_type: str | None = None,
    ) -> None:
        self._model_request_metadata = metadata
        self._model_context = {
            "agent_name": agent_name,
            "team_name": team_name,
            "round": round,
            "role": role,
            "step_type": step_type,
        }

    def record_model_response(self, text: str, metadata: dict[str, Any] | None = None) -> None:
        self._model_response_text = text
        self._model_response_metadata = metadata or {}
        self._model_calls.append(
            ModelTrace(
                request_metadata=self._model_request_metadata,
                response_text=text,
                response_metadata=self._model_response_metadata,
                agent_name=self._model_context.get("agent_name"),
                team_name=self._model_context.get("team_name"),
                round=self._model_context.get("round"),
                role=self._model_context.get("role"),
                step_type=self._model_context.get("step_type"),
            )
        )

    def record_tool_call(
        self,
        *,
        tool_name: str,
        tool_input: dict[str, Any],
        result: ToolResult,
    ) -> None:
        self._tool_calls.append(
            ToolCallTrace(
                tool_name=tool_name,
                input=tool_input,
                output=result.output,
                stdout=result.stdout,
                stderr=result.stderr,
                exit_code=result.exit_code,
                elapsed_seconds=result.elapsed_seconds,
                error=result.error,
                artifacts=result.artifacts,
                metadata=result.metadata,
            )
        )

    def record_error(self, error: str) -> None:
        self._errors.append(error)

    def record_event(
        self,
        event_type: str,
        *,
        agent: str | None = None,
        payload: dict[str, Any] | None = None,
        team: str | None = None,
        round: int | None = None,
        role: str | None = None,
        step_type: str | None = None,
        status: str | None = None,
    ) -> TraceEvent:
        event = TraceEvent(
            event_id=str(uuid.uuid4()),
            run_id=self.run_id,
            timestamp=utc_now_iso(),
            type=event_type,
            agent=agent,
            payload=payload or {},
            team=team or self.team_name,
            round=round,
            role=role,
            step_type=step_type,
            status=status,
        )
        self._events.append(event)
        return event

    def snapshot(self, *, ended_at: str | None = None) -> Trace:
        model = self._model_calls[-1] if self._model_calls else ModelTrace(
            request_metadata=self._model_request_metadata,
            response_text=self._model_response_text,
            response_metadata=self._model_response_metadata,
            agent_name=self._model_context.get("agent_name"),
            team_name=self._model_context.get("team_name"),
            round=self._model_context.get("round"),
            role=self._model_context.get("role"),
            step_type=self._model_context.get("step_type"),
        )
        return Trace(
            schema_version=TRACE_SCHEMA_VERSION,
            run_id=self.run_id,
            task=self.task,
            agent_name=self.agent_name,
            started_at=self.started_at,
            ended_at=ended_at,
            team_name=self.team_name,
            status=self.status,
            model=model,
            model_calls=list(self._model_calls),
            tool_calls=list(self._tool_calls),
            events=list(self._events),
            errors=list(self._errors),
        )

    def finish(self, *, status: str | None = None) -> Trace:
        if status is not None:
            self.status = status
        return self.snapshot(ended_at=utc_now_iso())
