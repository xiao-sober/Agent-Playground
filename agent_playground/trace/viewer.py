from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def format_trace(trace_or_data: Any) -> str:
    data = _as_dict(trace_or_data)
    agent_label = data.get("team_name") or data["agent_name"]
    lines = [
        f"Run: {data['run_id']}",
        f"Agent: {agent_label}",
        f"Task: {data['task']}",
        f"Started: {data['started_at']}",
        f"Ended: {data.get('ended_at')}",
    ]
    if data.get("status"):
        lines.append(f"Status: {data['status']}")

    model = data.get("model") or {}
    response_text = model.get("response_text")
    if response_text:
        lines.extend(["", "Model response:", response_text])

    tool_calls = data.get("tool_calls") or []
    for index, tool_call in enumerate(tool_calls, start=1):
        lines.extend(
            [
                "",
                f"Tool call {index}: {tool_call['tool_name']}",
                f"Exit code: {tool_call.get('exit_code')}",
                f"Elapsed: {tool_call.get('elapsed_seconds'):.3f}s",
            ]
        )
        if tool_call.get("stdout"):
            lines.extend(["stdout:", tool_call["stdout"].rstrip()])
        if tool_call.get("stderr"):
            lines.extend(["stderr:", tool_call["stderr"].rstrip()])
        if tool_call.get("error"):
            lines.extend(["error:", tool_call["error"]])
        if tool_call.get("artifacts"):
            lines.extend(["artifacts:", ", ".join(tool_call["artifacts"])])

    if data.get("errors"):
        lines.extend(["", "Errors:", *data["errors"]])

    return "\n".join(lines)


def format_timeline(trace_or_data: Any) -> str:
    data = _as_dict(trace_or_data)
    events = data.get("events") or []
    if not events:
        return format_trace(data)

    lines: list[str] = []
    for event in events:
        event_type = event.get("type")
        round_number = event.get("round")
        if round_number is not None:
            prefix = f"[round {round_number}]"
        elif event.get("team"):
            prefix = "[team]"
        else:
            prefix = "[agent]"
        agent = event.get("agent")
        role = event.get("role") or "agent"
        status = event.get("status")
        payload = event.get("payload") or {}

        if event_type in {
            "agent_call_started",
            "model_call_started",
            "model_call_completed",
            "tool_call_started",
            "tool_call_completed",
            "sandbox_execution_started",
            "sandbox_execution_completed",
        }:
            continue
        if event_type == "team_started":
            lines.append(f"{prefix} {event.get('team') or 'ReviewTeam'} started")
        elif event_type == "round_started":
            lines.append(f"{prefix} Round started")
        elif event_type == "agent_call_completed":
            verb = {
                "generator": "produced output",
                "reviewer": "returned feedback",
                "refiner": "produced revised output",
            }.get(role, "completed")
            lines.append(f"{prefix} {agent or role} {verb}")
        elif event_type == "review_completed":
            lines.append(f"{prefix} Reviewer returned {status}")
        elif event_type == "refine_started":
            lines.append(f"{prefix} Refiner started")
        elif event_type == "round_completed":
            lines.append(f"{prefix} Round completed: {status}")
        elif event_type == "team_completed":
            lines.append(f"{prefix} ReviewTeam completed: {status}")
        elif event_type == "team_failed":
            lines.append(f"{prefix} ReviewTeam failed: {payload.get('error', 'unknown error')}")
        else:
            detail = f": {status}" if status else ""
            lines.append(f"{prefix} {event_type}{detail}")

    return "\n".join(lines)


def format_events(trace_or_data: Any) -> str:
    data = _as_dict(trace_or_data)
    events = data.get("events") or []
    lines: list[str] = []
    for event in events:
        parts = [
            event.get("timestamp", ""),
            event.get("type", ""),
        ]
        if event.get("agent"):
            parts.append(f"agent={event['agent']}")
        if event.get("role"):
            parts.append(f"role={event['role']}")
        if event.get("round") is not None:
            parts.append(f"round={event['round']}")
        if event.get("status"):
            parts.append(f"status={event['status']}")
        lines.append(" | ".join(parts))
    return "\n".join(lines)


def load_trace(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _as_dict(trace_or_data: Any) -> dict[str, Any]:
    if hasattr(trace_or_data, "to_dict"):
        return trace_or_data.to_dict()
    return dict(trace_or_data)
