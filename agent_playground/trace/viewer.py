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

    model_calls = data.get("model_calls") or []
    tool_calls = data.get("tool_calls") or []
    events = data.get("events") or []
    if model_calls or tool_calls or events:
        lines.append(
            f"Summary: {len(model_calls)} model call(s), "
            f"{len(tool_calls)} tool call(s), {len(events)} event(s)"
        )

    if len(model_calls) > 1:
        lines.extend(["", "Model calls:"])
        for index, call in enumerate(model_calls, start=1):
            label = _model_call_label(call)
            preview = _one_line(call.get("response_text", ""), max_length=120)
            lines.append(f"{index}. {label} -> {preview}")

    review_lines = _format_review_decisions(events)
    if review_lines:
        lines.extend(["", "Review decisions:", *review_lines])

    model = data.get("model") or {}
    response_text = model.get("response_text")
    if response_text and len(model_calls) <= 1:
        lines.extend(["", "Model response:", response_text])

    for index, tool_call in enumerate(tool_calls, start=1):
        lines.extend(
            [
                "",
                f"Tool call {index}: {tool_call['tool_name']}",
                f"Exit code: {tool_call.get('exit_code')}",
                f"Elapsed: {tool_call.get('elapsed_seconds'):.3f}s",
            ]
        )
        sandbox_summary = _format_sandbox_metadata(tool_call.get("metadata") or {})
        if sandbox_summary:
            lines.append(f"Sandbox: {sandbox_summary}")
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
            detail = _format_review_event_detail(payload)
            lines.append(f"{prefix} Reviewer returned {status}{detail}")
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


def _model_call_label(call: dict[str, Any]) -> str:
    parts: list[str] = []
    if call.get("round") is not None:
        parts.append(f"round {call['round']}")
    if call.get("agent_name"):
        parts.append(str(call["agent_name"]))
    if call.get("role"):
        parts.append(f"role={call['role']}")
    if call.get("step_type"):
        parts.append(f"step={call['step_type']}")
    return ", ".join(parts) if parts else "model"


def _format_review_decisions(events: list[dict[str, Any]]) -> list[str]:
    lines: list[str] = []
    for event in events:
        if event.get("type") != "review_completed":
            continue
        payload = event.get("payload") or {}
        status = event.get("status") or payload.get("status") or "unknown"
        round_part = f"round {event['round']}" if event.get("round") is not None else "review"
        reason = payload.get("reason")
        issues = payload.get("issues") or []
        suggestions = payload.get("suggestions") or []
        pieces = [f"{round_part}: {status}"]
        if reason:
            pieces.append(f"reason={_one_line(str(reason), max_length=100)}")
        if issues:
            pieces.append(f"issues={len(issues)}")
        if suggestions:
            pieces.append(f"suggestions={len(suggestions)}")
        if payload.get("parse_error"):
            pieces.append(f"parse_error={_one_line(str(payload['parse_error']), max_length=100)}")
        lines.append("; ".join(pieces))
    return lines


def _format_review_event_detail(payload: dict[str, Any]) -> str:
    details: list[str] = []
    reason = payload.get("reason")
    issues = payload.get("issues") or []
    parse_error = payload.get("parse_error")
    if reason:
        details.append(f"reason={_one_line(str(reason), max_length=80)}")
    if issues:
        details.append(f"issues={len(issues)}")
    if parse_error:
        details.append(f"parse_error={_one_line(str(parse_error), max_length=80)}")
    return f" ({'; '.join(details)})" if details else ""


def _format_sandbox_metadata(metadata: dict[str, Any]) -> str:
    if not metadata:
        return ""
    parts: list[str] = []
    backend = metadata.get("backend")
    if backend:
        parts.append(str(backend))
    image = metadata.get("image")
    if image:
        parts.append(f"image={image}")
    timeout = metadata.get("timeout_seconds")
    if timeout is not None:
        parts.append(f"timeout={timeout}s")
    if metadata.get("network_disabled") is True:
        parts.append("network=disabled")
    elif metadata.get("network_disabled") is False:
        parts.append("network=enabled")
    if metadata.get("read_only_root") is True:
        parts.append("root=read-only")
    memory_limit = metadata.get("memory_limit")
    if memory_limit:
        parts.append(f"memory={memory_limit}")
    cpus = metadata.get("cpus")
    if cpus is not None:
        parts.append(f"cpus={cpus}")
    note = metadata.get("note")
    if note:
        parts.append(str(note))
    return "; ".join(parts)


def _one_line(text: str, *, max_length: int) -> str:
    compact = " ".join(text.split())
    if len(compact) <= max_length:
        return compact
    return f"{compact[: max_length - 3]}..."
