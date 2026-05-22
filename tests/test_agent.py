from agent_playground import Agent, FakeModelAdapter, PythonTool, SubprocessSandbox


def test_agent_run_executes_python_and_exports_trace(tmp_path):
    model = FakeModelAdapter(
        """Here is the code:
```python
print("hello from agent")
```
"""
    )
    agent = Agent(
        name="tester",
        model=model,
        tools=[PythonTool(sandbox=SubprocessSandbox(workspace=tmp_path / "sandbox"))],
        trace_dir=tmp_path / "traces",
    )

    run = agent.run("Say hello with Python.")

    assert "hello from agent" in run.output_text
    assert run.trace_path is not None
    assert run.trace_path.exists()
    assert run.trace.model.response_text.startswith("Here is the code")
    assert run.trace.tool_calls[0].tool_name == "python"
    assert run.trace.tool_calls[0].exit_code == 0
    assert run.trace.tool_calls[0].metadata["backend"] == "subprocess"
    assert model.requests[0]["task"] == "Say hello with Python."


def test_agent_run_executes_json_tool_call(tmp_path):
    model = FakeModelAdapter(
        '{"action": "run_python", "code": "print(\\"hello from json tool\\")"}'
    )
    agent = Agent(
        name="tester",
        model=model,
        tools=[PythonTool(sandbox=SubprocessSandbox(workspace=tmp_path / "sandbox"))],
        trace_dir=tmp_path / "traces",
    )

    run = agent.run("Use the JSON tool protocol.")

    assert "hello from json tool" in run.output
    assert run.trace.tool_calls[0].input["source"] == "json_tool_call"
