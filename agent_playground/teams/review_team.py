from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from agent_playground.agents.base import Agent
from agent_playground.trace.events import Trace
from agent_playground.trace.export import export_trace
from agent_playground.trace.recorder import TraceRecorder


@dataclass(frozen=True)
class ReviewDecision:
    status: str
    issues: list[str]
    suggestions: list[str]
    reason: str
    raw_output: str
    parse_error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "issues": self.issues,
            "suggestions": self.suggestions,
            "reason": self.reason,
            "raw_output": self.raw_output,
            "parse_error": self.parse_error,
        }


@dataclass(frozen=True)
class ReviewTeamRun:
    run_id: str
    task: str
    output: str
    status: str
    rounds: int
    stop_reason: str
    trace: Trace
    review_history: list[dict[str, Any]] = field(default_factory=list)
    trace_path: Path | None = None


class ReviewTeam:
    """Fixed Generate -> Review -> Refine loop for Phase 2."""

    def __init__(
        self,
        *,
        generator: Agent,
        reviewer: Agent,
        refiner: Agent,
        max_rounds: int = 3,
        name: str = "review-team",
        trace_dir: str | Path | None = "traces",
    ) -> None:
        if max_rounds < 1:
            raise ValueError("ReviewTeam requires max_rounds >= 1.")

        self.generator = generator
        self.reviewer = reviewer
        self.refiner = refiner
        self.max_rounds = max_rounds
        self.name = name
        self.trace_dir = Path(trace_dir) if trace_dir is not None else None

    def run(self, task: str) -> ReviewTeamRun:
        recorder = TraceRecorder(
            run_id=str(uuid.uuid4()),
            task=task,
            agent_name=self.name,
            team_name=self.name,
        )
        review_history: list[dict[str, Any]] = []
        current_output = ""
        status = "fail"
        stop_reason = "not_started"
        rounds = 0

        recorder.record_event(
            "team_started",
            payload={
                "task": task,
                "team": self.name,
                "max_rounds": self.max_rounds,
            },
        )

        try:
            generator_run = self.generator.run(
                task,
                recorder=recorder,
                trace_context={
                    "team": self.name,
                    "round": 1,
                    "role": "generator",
                    "step_type": "generate",
                },
                write_trace=False,
            )
            current_output = generator_run.output

            for round_number in range(1, self.max_rounds + 1):
                rounds = round_number
                recorder.record_event(
                    "round_started",
                    round=round_number,
                    status="started",
                    payload={"current_output": current_output},
                )

                reviewer_run = self.reviewer.run(
                    self._build_review_prompt(task, current_output),
                    recorder=recorder,
                    trace_context={
                        "team": self.name,
                        "round": round_number,
                        "role": "reviewer",
                        "step_type": "review",
                    },
                    write_trace=False,
                )
                decision = parse_review_decision(reviewer_run.output)
                if decision.parse_error is not None:
                    recorder.record_error(
                        f"Invalid reviewer JSON in round {round_number}: {decision.parse_error}"
                    )

                history_item = {"round": round_number, **decision.to_dict()}
                review_history.append(history_item)
                recorder.record_event(
                    "review_completed",
                    agent=self.reviewer.name,
                    round=round_number,
                    role="reviewer",
                    step_type="review",
                    status=decision.status,
                    payload=history_item,
                )

                if decision.status == "pass":
                    status = "pass"
                    stop_reason = "reviewer_passed"
                    recorder.record_event(
                        "round_completed",
                        round=round_number,
                        status=status,
                        payload={"reason": decision.reason},
                    )
                    break

                if round_number >= self.max_rounds:
                    status = "fail"
                    stop_reason = "max_rounds_reached"
                    recorder.record_event(
                        "round_completed",
                        round=round_number,
                        status=status,
                        payload={
                            "reason": "max_rounds reached",
                            "review": history_item,
                        },
                    )
                    break

                recorder.record_event(
                    "refine_started",
                    agent=self.refiner.name,
                    round=round_number,
                    role="refiner",
                    step_type="refine",
                    status="started",
                    payload={"review": history_item},
                )
                refiner_run = self.refiner.run(
                    self._build_refine_prompt(task, current_output, decision),
                    recorder=recorder,
                    trace_context={
                        "team": self.name,
                        "round": round_number,
                        "role": "refiner",
                        "step_type": "refine",
                    },
                    write_trace=False,
                )
                current_output = refiner_run.output
                recorder.record_event(
                    "round_completed",
                    round=round_number,
                    status="fail",
                    payload={"next_round": round_number + 1},
                )

            recorder.record_event(
                "team_completed",
                status=status,
                payload={
                    "rounds": rounds,
                    "stop_reason": stop_reason,
                    "final_output": current_output,
                    "review_history": review_history,
                },
            )
        except Exception as exc:
            status = "fail"
            stop_reason = "team_failed"
            recorder.record_error(str(exc))
            recorder.record_event(
                "team_failed",
                status="error",
                payload={
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                    "round": rounds,
                },
            )

        trace = recorder.finish(status=status)
        trace_path = self._write_trace(trace)
        return ReviewTeamRun(
            run_id=recorder.run_id,
            task=task,
            output=current_output,
            status=status,
            rounds=rounds,
            stop_reason=stop_reason,
            review_history=review_history,
            trace_path=trace_path,
            trace=trace,
        )

    def _write_trace(self, trace: Trace) -> Path | None:
        if self.trace_dir is None:
            return None
        return export_trace(trace, self.trace_dir / f"{trace.run_id}.json")

    @staticmethod
    def _build_review_prompt(task: str, current_output: str) -> str:
        return (
            "Review the current output against the original task.\n"
            "Return only JSON with status, issues, suggestions, and reason.\n\n"
            f"Original task:\n{task}\n\n"
            f"Current output:\n{current_output}"
        )

    @staticmethod
    def _build_refine_prompt(task: str, current_output: str, review: ReviewDecision) -> str:
        return (
            "Refine the current output using the reviewer feedback.\n"
            "Preserve correct parts and only change what is necessary.\n\n"
            f"Original task:\n{task}\n\n"
            f"Current output:\n{current_output}\n\n"
            f"Issues:\n{json.dumps(review.issues, ensure_ascii=False)}\n\n"
            f"Suggestions:\n{json.dumps(review.suggestions, ensure_ascii=False)}\n\n"
            f"Reason:\n{review.reason}"
        )


def parse_review_decision(raw_output: str) -> ReviewDecision:
    try:
        data = json.loads(_extract_json(raw_output))
        if not isinstance(data, dict):
            raise ValueError("review output must be a JSON object")

        status = data.get("status")
        if status not in {"pass", "fail"}:
            raise ValueError("review status must be 'pass' or 'fail'")

        return ReviewDecision(
            status=status,
            issues=_optional_string_list(data, "issues"),
            suggestions=_optional_string_list(data, "suggestions"),
            reason=_optional_string(data, "reason"),
            raw_output=raw_output,
        )
    except Exception as exc:
        return ReviewDecision(
            status="fail",
            issues=["Reviewer output was not valid JSON."],
            suggestions=["Return JSON with status, issues, suggestions, and reason."],
            reason="Reviewer feedback could not be parsed.",
            raw_output=raw_output,
            parse_error=str(exc),
        )


def _extract_json(raw_output: str) -> str:
    fenced = re.search(r"```(?:json)?\s*(.*?)```", raw_output, flags=re.IGNORECASE | re.DOTALL)
    if fenced:
        return fenced.group(1).strip()

    start = raw_output.find("{")
    end = raw_output.rfind("}")
    if start != -1 and end != -1 and end > start:
        return raw_output[start : end + 1]

    return raw_output.strip()


def _optional_string_list(data: dict[str, object], key: str) -> list[str]:
    value = data.get(key, [])
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError(f"review field {key!r} must be a list")
    if not all(isinstance(item, str) for item in value):
        raise ValueError(f"review field {key!r} must contain only strings")
    return value


def _optional_string(data: dict[str, object], key: str) -> str:
    value = data.get(key, "")
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError(f"review field {key!r} must be a string")
    return value
