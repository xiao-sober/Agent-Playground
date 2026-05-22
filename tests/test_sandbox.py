from pathlib import Path
import subprocess

import pytest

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
    assert result.metadata["backend"] == "subprocess"
    assert result.metadata["workspace"] == "configured"
    assert result.metadata["network_disabled"] is True


def test_subprocess_sandbox_times_out(tmp_path):
    sandbox = SubprocessSandbox(workspace=tmp_path, timeout_seconds=0.2)

    result = sandbox.run_python("while True:\n    pass\n")

    assert result.exit_code is None
    assert result.error is not None
    assert "timed out" in result.error
    assert result.metadata["backend"] == "subprocess"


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

    command = sandbox._build_command(Path(tmp_path), "agent-playground-test")

    assert command[:2] == ["docker", "run"]
    assert "--name" in command
    assert "agent-playground-test" in command
    assert "--network" in command
    assert "none" in command
    assert "--memory" in command
    assert "128m" in command
    assert "--cpus" in command
    assert "0.5" in command
    assert "--pids-limit" in command
    assert "--read-only" in command
    assert "--tmpfs" in command
    assert "--cap-drop" in command
    assert "ALL" in command
    assert "--security-opt" in command
    assert "no-new-privileges" in command
    assert "python:test" in command


def test_docker_sandbox_describes_policy(tmp_path):
    sandbox = DockerSandbox(
        image="python:test",
        workspace=tmp_path,
        timeout_seconds=3,
        memory_limit="128m",
        cpus=0.5,
    )

    metadata = sandbox.describe()

    assert metadata["backend"] == "docker"
    assert metadata["image"] == "python:test"
    assert metadata["workspace"] == "configured"
    assert metadata["network_disabled"] is True
    assert metadata["read_only_root"] is True
    assert metadata["memory_limit"] == "128m"
    assert metadata["note"].startswith("isolated for local experimentation")


def test_docker_sandbox_reports_missing_executable():
    sandbox = DockerSandbox(docker_executable="missing-docker-command-for-test")

    result = sandbox.run_python("print('hello')")

    assert result.exit_code is None
    assert result.error == "Docker executable not found: missing-docker-command-for-test"
    assert result.metadata["backend"] == "docker"


def test_docker_sandbox_runs_code_and_collects_artifacts_when_available(tmp_path):
    _skip_if_docker_unavailable()
    workspace = tmp_path / "docker"
    sandbox = DockerSandbox(workspace=workspace, timeout_seconds=8)

    result = sandbox.run_python(
        """
from pathlib import Path
Path("answer.txt").write_text("42", encoding="utf-8")
print("done")
"""
    )

    assert result.exit_code == 0
    assert result.error is None
    assert result.stdout == "done\n"
    assert result.stderr == ""
    assert result.artifacts == ["answer.txt"]
    assert (workspace / "answer.txt").read_text(encoding="utf-8") == "42"
    assert result.metadata["backend"] == "docker"
    assert result.metadata["read_only_root"] is True
    assert result.metadata["network_disabled"] is True


def test_docker_sandbox_disables_network_when_available(tmp_path):
    _skip_if_docker_unavailable()
    sandbox = DockerSandbox(workspace=tmp_path / "docker", timeout_seconds=8)

    result = sandbox.run_python(
        """
import socket
socket.create_connection(("example.com", 80), timeout=1)
"""
    )

    assert result.exit_code != 0
    assert result.error is None


def test_docker_sandbox_uses_read_only_root_when_available(tmp_path):
    _skip_if_docker_unavailable()
    sandbox = DockerSandbox(workspace=tmp_path / "docker", timeout_seconds=8)

    result = sandbox.run_python(
        """
from pathlib import Path
Path("/outside-workspace.txt").write_text("nope", encoding="utf-8")
"""
    )

    assert result.exit_code != 0
    assert result.error is None
    assert "Read-only file system" in result.stderr


def test_docker_sandbox_times_out_when_available(tmp_path):
    _skip_if_docker_unavailable()
    sandbox = DockerSandbox(workspace=tmp_path / "docker", timeout_seconds=1)

    result = sandbox.run_python("while True:\n    pass\n")

    assert result.exit_code is None
    assert result.error is not None
    assert "timed out" in result.error
    assert result.metadata["backend"] == "docker"


def _skip_if_docker_unavailable() -> None:
    if not _command_succeeds(["docker", "version"]):
        pytest.skip("Docker is not available.")
    if not _command_succeeds(["docker", "image", "inspect", "python:3.11-slim"]):
        pytest.skip("python:3.11-slim image is not available.")


def _command_succeeds(command: list[str]) -> bool:
    try:
        completed = subprocess.run(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=10,
            shell=False,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False
    return completed.returncode == 0
