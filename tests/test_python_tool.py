from agent_playground import PythonTool, SubprocessSandbox


def test_python_tool_returns_structured_output(tmp_path):
    tool = PythonTool(sandbox=SubprocessSandbox(workspace=tmp_path))

    result = tool.run({"code": 'print("tool ok")'})

    assert result.exit_code == 0
    assert result.stdout == "tool ok\n"
    assert result.output == "tool ok\n"
    assert result.error is None
    assert result.metadata["backend"] == "subprocess"
    assert result.metadata["note"].startswith("isolated for local experimentation")


def test_python_tool_captures_stderr_and_nonzero_exit(tmp_path):
    tool = PythonTool(sandbox=SubprocessSandbox(workspace=tmp_path))

    result = tool.run(
        {
            "code": (
                "import sys\n"
                "print('problem', file=sys.stderr)\n"
                "raise SystemExit(7)\n"
            )
        }
    )

    assert result.exit_code == 7
    assert result.stdout == ""
    assert "problem" in result.stderr
    assert "problem" in result.output


def test_python_tool_describes_sandbox_policy(tmp_path):
    tool = PythonTool(sandbox=SubprocessSandbox(workspace=tmp_path, timeout_seconds=7))

    description = tool.describe()

    assert description["sandbox"]["backend"] == "subprocess"
    assert description["sandbox"]["timeout_seconds"] == 7
    assert description["sandbox"]["network_disabled"] is True
