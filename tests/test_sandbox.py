from pathlib import Path

from agent_playground import DockerSandbox, SubprocessSandbox


def test_subprocess_sandbox_runs_code_and_collects_artifacts(tmp_path):
    sandbox = SubprocessSandbox(workspace=tmp_path, timeout_seconds=2)

    result = sandbox.run_python(
        """
from pathlib import Path
Path("answer.txt").write_text("42", encoding="utf-8")
print("done")
"""
    )

    assert result.exit_code == 0
    assert result.stdout == "done\n"
    assert result.stderr == ""
    assert "answer.txt" in result.artifacts


def test_subprocess_sandbox_times_out(tmp_path):
    sandbox = SubprocessSandbox(workspace=tmp_path, timeout_seconds=0.2)

    result = sandbox.run_python("while True:\n    pass\n")

    assert result.exit_code is None
    assert result.error is not None
    assert "timed out" in result.error


def test_subprocess_sandbox_blocks_common_writes_outside_workspace(tmp_path):
    workspace = tmp_path / "sandbox"
    outside_file = tmp_path / "outside.txt"
    sandbox = SubprocessSandbox(workspace=workspace, timeout_seconds=2)

    result = sandbox.run_python(
        """
from pathlib import Path
Path("../outside.txt").write_text("nope", encoding="utf-8")
"""
    )

    assert result.exit_code != 0
    assert "Sandbox blocked write outside workspace" in result.stderr
    assert not outside_file.exists()


def test_subprocess_sandbox_blocks_network_by_default(tmp_path):
    sandbox = SubprocessSandbox(workspace=tmp_path, timeout_seconds=2)

    result = sandbox.run_python(
        """
import socket
socket.create_connection(("example.com", 80), timeout=1)
"""
    )

    assert result.exit_code != 0
    assert "Sandbox blocked network access" in result.stderr


def test_docker_sandbox_builds_restricted_command(tmp_path):
    sandbox = DockerSandbox(
        image="python:test",
        timeout_seconds=3,
        memory_limit="128m",
        cpus=0.5,
        docker_executable="docker",
    )

    command = sandbox._build_command(Path(tmp_path))

    assert command[:2] == ["docker", "run"]
    assert "--network" in command
    assert "none" in command
    assert "--memory" in command
    assert "128m" in command
    assert "--cpus" in command
    assert "0.5" in command
    assert "python:test" in command
