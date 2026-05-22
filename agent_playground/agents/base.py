from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

from agent_playground.models.base import ModelAdapter
from agent_playground.tools.base import Tool
from agent_playground.trace.events import EventType, Trace
from agent_playground.trace.export import export_trace
from agent_playground.trace.recorder import TraceRecorder


@dataclass(frozen=True)
class Run:
    """Result of a single agent run."""

    run_id: str
    task: str
    agent_name: str
    output_text: str
    trace_path: Path | None
    trace: Trace

    @property
    def output(self) -> str:
        return self.output_text


class Agent:
    """Minimal single-agent execution flow for Phase 1.

    The agent asks one model for Python code, runs that code through the
    configured Python tool, and records a structured trace for the whole run.
    """

    def __init__(
        self,
        name: str,
        model: ModelAdapter,
        tools: Sequence[Tool] | None = None,
        system_prompt: str = "",
        trace_dir: str | Path | None = "traces",
    ) -> None:
        self.name = name
        self.model = model
        self.tools = {tool.name: tool for tool in tools or []}
        self.system_prompt = system_prompt
        self.trace_dir = Path(trace_dir) if trace_dir is not None else None

    def run(
        self,
        task: str,
        *,
        recorder: TraceRecorder | None = None,
        trace_context: Mapping[str, object] | None = None,
        write_trace: bool = True,
    ) -> Run:
        owns_trace = recorder is None
        if recorder is None:
            recorder = TraceRecorder(run_id=str(uuid.uuid4()), task=task, agent_name=self.name)
        context = dict(trace_context or {})

        request_metadata = {
            "model_adapter": type(self.model).__name__,
            "model": _safe_model_metadata(self.model),
            "system_prompt": self.system_prompt,
            "tools": [tool.describe() for tool in self.tools.values()],
        }
        recorder.record_model_request(
            request_metadata,
            agent_name=self.name,
            team_name=_context_str(context, "team"),
            round=_context_int(context, "round"),
            role=_context_str(context, "role"),
            step_type=_context_str(context, "step_type"),
        )
        recorder.record_event(
            EventType.AGENT_CALL_STARTED,
            agent=self.name,
            payload={"task": task, "request_metadata": request_metadata},
            team=_context_str(context, "team"),
            round=_context_int(context, "round"),
            role=_context_str(context, "role"),
            step_type=_context_str(context, "step_type"),
        )

        try:
            model_task = self._build_model_task(task)
            recorder.record_event(
                EventType.MODEL_CALL_STARTED,
                agent=self.name,
                payload={"task": model_task, "request_metadata": request_metadata},
                team=_context_str(context, "team"),
                round=_context_int(context, "round"),
                role=_context_str(context, "role"),
                step_type=_context_str(context, "step_type"),
            )
            model_response = self.model.generate(
                model_task,
                tools=[tool.describe() for tool in self.tools.values()],
            )
            recorder.record_model_response(model_response.text, model_response.metadata)
            recorder.record_event(
                EventType.MODEL_CALL_COMPLETED,
                agent=self.name,
                payload={
                    "response_text": model_response.text,
                    "response_metadata": model_response.metadata,
                },
                team=_context_str(context, "team"),
                round=_context_int(context, "round"),
                role=_context_str(context, "role"),
                step_type=_context_str(context, "step_type"),
                status="completed",
            )

            tool_input = self._extract_python_tool_input(model_response.text)
            python_tool = self.tools.get("python")

            if python_tool is not None and tool_input is not None:
                recorder.record_event(
                    EventType.TOOL_CALL_STARTED,
                    agent=self.name,
                    payload={"tool_name": python_tool.name, "input": dict(tool_input)},
                    team=_context_str(context, "team"),
                    round=_context_int(context, "round"),
                    role=_context_str(context, "role"),
                    step_type=_context_str(context, "step_type"),
                )
                recorder.record_event(
                    EventType.SANDBOX_EXECUTION_STARTED,
                    agent=self.name,
                    payload={"tool_name": python_tool.name},
                    team=_context_str(context, "team"),
                    round=_context_int(context, "round"),
                    role=_context_str(context, "role"),
                    step_type=_context_str(context, "step_type"),
                )
                tool_result = python_tool.run(tool_input)
                recorder.record_event(
                    EventType.SANDBOX_EXECUTION_COMPLETED,
                    agent=self.name,
                    payload={
                        "tool_name": python_tool.name,
                        "stdout": tool_result.stdout,
                        "stderr": tool_result.stderr,
                        "exit_code": tool_result.exit_code,
                        "elapsed_seconds": tool_result.elapsed_seconds,
                        "error": tool_result.error,
                        "artifacts": tool_result.artifacts,
                        "metadata": tool_result.metadata,
                    },
                    team=_context_str(context, "team"),
                    round=_context_int(context, "round"),
                    role=_context_str(context, "role"),
                    step_type=_context_str(context, "step_type"),
                    status="error" if tool_result.error else "completed",
                )
                recorder.record_tool_call(
                    tool_name=python_tool.name,
                    tool_input=dict(tool_input),
                    result=tool_result,
                )
                recorder.record_event(
                    EventType.TOOL_CALL_COMPLETED,
                    agent=self.name,
                    payload={
                        "tool_name": python_tool.name,
                        "input": dict(tool_input),
                        "output": tool_result.output,
                        "stdout": tool_result.stdout,
                        "stderr": tool_result.stderr,
                        "exit_code": tool_result.exit_code,
                        "elapsed_seconds": tool_result.elapsed_seconds,
                        "error": tool_result.error,
                        "artifacts": tool_result.artifacts,
                        "metadata": tool_result.metadata,
                    },
                    team=_context_str(context, "team"),
                    round=_context_int(context, "round"),
                    role=_context_str(context, "role"),
                    step_type=_context_str(context, "step_type"),
                    status="error" if tool_result.error else "completed",
                )
                output_text = tool_result.output
            else:
                output_text = model_response.text

            recorder.record_event(
                EventType.AGENT_CALL_COMPLETED,
                agent=self.name,
                payload={
                    "model_response_text": model_response.text,
                    "model_response_metadata": model_response.metadata,
                    "output_text": output_text,
                },
                team=_context_str(context, "team"),
                round=_context_int(context, "round"),
                role=_context_str(context, "role"),
                step_type=_context_str(context, "step_type"),
                status="completed",
            )
        except Exception as exc:
            recorder.record_error(str(exc))
            recorder.record_event(
                EventType.AGENT_CALL_COMPLETED,
                agent=self.name,
                payload={"error_type": type(exc).__name__, "error": str(exc)},
                team=_context_str(context, "team"),
                round=_context_int(context, "round"),
                role=_context_str(context, "role"),
                step_type=_context_str(context, "step_type"),
                status="error",
            )
            output_text = ""

        trace = recorder.finish(status="completed") if owns_trace else recorder.snapshot()
        trace_path = self._write_trace(trace) if owns_trace and write_trace else None

        return Run(
            run_id=recorder.run_id,
            task=task,
            agent_name=self.name,
            output_text=output_text,
            trace_path=trace_path,
            trace=trace,
        )

    def _build_model_task(self, task: str) -> str:
        if not self.system_prompt:
            return task
        return f"{self.system_prompt}\n\nUser task:\n{task}"

    def _write_trace(self, trace: Trace) -> Path | None:
        if self.trace_dir is None:
            return None
        trace_path = self.trace_dir / f"{trace.run_id}.json"
        return export_trace(trace, trace_path)

    @staticmethod
    def _extract_python_tool_input(text: str) -> Mapping[str, str] | None:
        json_tool_call = Agent._extract_json_tool_call(text)
        if json_tool_call is not None:
            action = json_tool_call.get("action")
            code = json_tool_call.get("code")
            if action in {"run_python", "python"} and isinstance(code, str) and code.strip():
                return {
                    "code": code,
                    "source": "json_tool_call",
                }

        code = Agent._extract_python_code(text)
        if code is not None:
            return {
                "code": code,
                "source": "fenced_code_block",
            }
        return None

    @staticmethod
    def _extract_json_tool_call(text: str) -> Mapping[str, object] | None:
        candidates: list[str] = []
        fenced_json = re.search(
            r"```(?:json)?\s*(.*?)```",
            text,
            flags=re.IGNORECASE | re.DOTALL,
        )
        if fenced_json:
            candidates.append(fenced_json.group(1).strip())

        stripped = text.strip()
        candidates.append(stripped)

        start = stripped.find("{")
        end = stripped.rfind("}")
        if start != -1 and end != -1 and end > start:
            candidates.append(stripped[start : end + 1])

        for candidate in candidates:
            try:
                data = json.loads(candidate)
            except json.JSONDecodeError:
                continue
            if isinstance(data, Mapping):
                return data
        return None

    @staticmethod
    def _extract_python_code(text: str) -> str | None:
        fenced_python = re.search(
            r"```(?:python|py)\s*(.*?)```",
            text,
            flags=re.IGNORECASE | re.DOTALL,
        )
        if fenced_python:
            return fenced_python.group(1).strip()

        fenced_any = re.search(r"```\s*(.*?)```", text, flags=re.DOTALL)
        if fenced_any:
            return fenced_any.group(1).strip()

        return None


def _context_str(context: Mapping[str, object], key: str) -> str | None:
    value = context.get(key)
    return value if isinstance(value, str) else None


def _context_int(context: Mapping[str, object], key: str) -> int | None:
    value = context.get(key)
    return value if isinstance(value, int) else None


def _safe_model_metadata(model: ModelAdapter) -> Mapping[str, object]:
    describe = getattr(model, "describe", None)
    if not callable(describe):
        return {}
    metadata = describe()
    if not isinstance(metadata, Mapping):
        return {}
    return {
        key: value
        for key, value in metadata.items()
        if "key" not in str(key).lower() and "secret" not in str(key).lower()
    }
