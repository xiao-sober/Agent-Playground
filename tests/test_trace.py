import json

from agent_playground.tools.base import ToolResult
from agent_playground.trace.export import export_trace
from agent_playground.trace.recorder import TraceRecorder
from agent_playground.trace.viewer import format_events


def test_trace_records_model_tool_and_json_export(tmp_path):
    recorder = TraceRecorder(run_id="run-1", task="demo", agent_name="agent")
    recorder.record_model_request({"model_adapter": "FakeModelAdapter"})
    recorder.record_model_response("```python\nprint(1)\n```", {"adapter": "fake"})
    recorder.record_tool_call(
        tool_name="python",
        tool_input={"code": "print(1)"},
        result=ToolResult(
            output="1\n",
            stdout="1\n",
            stderr="",
            exit_code=0,
            elapsed_seconds=0.01,
            artifacts=["result.txt"],
        ),
    )

    trace = recorder.finish()
    path = export_trace(trace, tmp_path / "trace.json")
    data = json.loads(path.read_text(encoding="utf-8"))

    assert data["run_id"] == "run-1"
    assert data["schema_version"] == "1.0"
    assert data["task"] == "demo"
    assert data["model"]["request_metadata"]["model_adapter"] == "FakeModelAdapter"
    assert data["model"]["response_text"].startswith("```python")
    assert data["model_calls"][0]["response_text"].startswith("```python")
    assert data["tool_calls"][0]["stdout"] == "1\n"
    assert data["tool_calls"][0]["artifacts"] == ["result.txt"]


def test_trace_records_multiple_model_calls_with_agent_context():
    recorder = TraceRecorder(
        run_id="team-run",
        task="demo",
        agent_name="review-team",
        team_name="review-team",
    )
    recorder.record_model_request(
        {"model_adapter": "FakeModelAdapter"},
        agent_name="generator",
        team_name="review-team",
        round=1,
        role="generator",
        step_type="generate",
    )
    recorder.record_model_response("initial", {"adapter": "fake"})
    recorder.record_model_request(
        {"model_adapter": "FakeModelAdapter"},
        agent_name="reviewer",
        team_name="review-team",
        round=1,
        role="reviewer",
        step_type="review",
    )
    recorder.record_model_response('{"status": "pass"}', {"adapter": "fake"})

    trace = recorder.finish(status="pass")
    data = trace.to_dict()

    assert data["model"]["agent_name"] == "reviewer"
    assert [call["agent_name"] for call in data["model_calls"]] == ["generator", "reviewer"]
    assert [call["role"] for call in data["model_calls"]] == ["generator", "reviewer"]
    assert [call["round"] for call in data["model_calls"]] == [1, 1]


def test_trace_records_structured_events():
    recorder = TraceRecorder(
        run_id="team-run",
        task="demo",
        agent_name="review-team",
        team_name="review-team",
    )
    recorder.record_event(
        "review_completed",
        agent="reviewer",
        round=2,
        role="reviewer",
        step_type="review",
        status="pass",
        payload={"reason": "ok"},
    )

    trace = recorder.finish(status="pass")
    event = trace.to_dict()["events"][0]

    assert trace.status == "pass"
    assert event["team"] == "review-team"
    assert event["round"] == 2
    assert event["role"] == "reviewer"
    assert event["status"] == "pass"


def test_format_events_outputs_one_line_per_event():
    recorder = TraceRecorder(run_id="run-1", task="demo", agent_name="agent")
    recorder.record_event("agent_call_started", agent="agent", role="generator", round=1)
    recorder.record_event("agent_call_completed", agent="agent", role="generator", round=1, status="completed")

    output = format_events(recorder.finish())

    assert "agent_call_started" in output
    assert "agent=agent" in output
    assert "role=generator" in output
    assert "status=completed" in output
