import sys

from agent_playground import FakeModelAdapter
from agent_playground.cli.main import main
from agent_playground.sandbox.base import SandboxResult
from agent_playground.trace.export import export_trace
from agent_playground.trace.recorder import TraceRecorder


def test_cli_trace_timeline(monkeypatch, capsys, tmp_path):
    recorder = TraceRecorder(run_id="run-1", task="demo", agent_name="team", team_name="team")
    recorder.record_event("team_started", team="team")
    trace_path = export_trace(recorder.finish(), tmp_path / "trace.json")
    monkeypatch.setattr(sys, "argv", ["agent-playground", "trace", str(trace_path), "--timeline"])

    main()

    assert "[team] team started" in capsys.readouterr().out


def test_cli_trace_events(monkeypatch, capsys, tmp_path):
    recorder = TraceRecorder(run_id="run-1", task="demo", agent_name="agent")
    recorder.record_event("agent_call_completed", agent="agent", role="generator", status="completed")
    trace_path = export_trace(recorder.finish(), tmp_path / "trace.json")
    monkeypatch.setattr(sys, "argv", ["agent-playground", "trace", str(trace_path), "--events"])

    main()

    output = capsys.readouterr().out
    assert "agent_call_completed" in output
    assert "role=generator" in output


def test_cli_trace_html(monkeypatch, capsys, tmp_path):
    recorder = TraceRecorder(run_id="run-1", task="demo", agent_name="agent")
    recorder.record_event("agent_call_completed", agent="agent", status="completed")
    trace_path = export_trace(recorder.finish(status="completed"), tmp_path / "trace.json")
    html_path = tmp_path / "trace.html"
    monkeypatch.setattr(
        sys,
        "argv",
        ["agent-playground", "trace", str(trace_path), "--html", str(html_path)],
    )

    main()

    assert "HTML trace written" in capsys.readouterr().out
    assert html_path.exists()
    assert "Agent Playground Trace" in html_path.read_text(encoding="utf-8")


def test_cli_trace_timeline_for_single_agent(monkeypatch, capsys, tmp_path):
    recorder = TraceRecorder(run_id="run-1", task="demo", agent_name="agent")
    recorder.record_event("agent_call_completed", agent="agent", status="completed")
    trace_path = export_trace(recorder.finish(), tmp_path / "trace.json")
    monkeypatch.setattr(sys, "argv", ["agent-playground", "trace", str(trace_path), "--timeline"])

    main()

    assert "[agent] agent completed" in capsys.readouterr().out


def test_cli_run_provider_uses_configured_model(monkeypatch, capsys):
    def fake_create_model_from_provider(*args, **kwargs):
        return FakeModelAdapter('{"action": "run_python", "code": "print(2 + 2)"}')

    monkeypatch.setattr(
        "agent_playground.cli.main.create_model_from_provider",
        fake_create_model_from_provider,
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "agent-playground",
            "run",
            "--provider",
            "bailian",
            "--model-alias",
            "single_agent",
            "print 2 + 2",
        ],
    )

    main()

    assert "4" in capsys.readouterr().out


def test_cli_run_provider_can_use_docker_sandbox(monkeypatch, capsys):
    created = {}

    def fake_create_model_from_provider(*args, **kwargs):
        return FakeModelAdapter('{"action": "run_python", "code": "print(7)"}')

    class FakeDockerSandbox:
        def __init__(self, *, image, timeout_seconds):
            created["image"] = image
            created["timeout_seconds"] = timeout_seconds

        def run_python(self, code):
            return SandboxResult(
                stdout=f"docker ran: {code}\n",
                stderr="",
                exit_code=0,
                elapsed_seconds=0.01,
            )

    monkeypatch.setattr(
        "agent_playground.cli.main.create_model_from_provider",
        fake_create_model_from_provider,
    )
    monkeypatch.setattr("agent_playground.cli.main.DockerSandbox", FakeDockerSandbox)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "agent-playground",
            "run",
            "--provider",
            "bailian",
            "--model-alias",
            "single_agent",
            "--sandbox",
            "docker",
            "--docker-image",
            "python:3.11-slim",
            "--timeout",
            "9",
            "print 7",
        ],
    )

    main()

    output = capsys.readouterr().out
    assert "docker ran: print(7)" in output
    assert created == {"image": "python:3.11-slim", "timeout_seconds": 9.0}
