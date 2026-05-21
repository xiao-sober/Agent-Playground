from __future__ import annotations

import subprocess
import tempfile
import time
from pathlib import Path

from agent_playground.sandbox.base import SandboxResult


class DockerSandbox:
    """Docker-backed Python sandbox for local experimentation.

    This uses the Docker CLI and a temporary workspace mount. It is still a
    local experimentation boundary, not a guarantee of complete security.
    """

    def __init__(
        self,
        *,
        image: str = "python:3.11-slim",
        timeout_seconds: float = 10.0,
        memory_limit: str | None = "256m",
        cpus: float | None = 1.0,
        network_disabled: bool = True,
        docker_executable: str = "docker",
    ) -> None:
        self.image = image
        self.timeout_seconds = timeout_seconds
        self.memory_limit = memory_limit
        self.cpus = cpus
        self.network_disabled = network_disabled
        self.docker_executable = docker_executable

    def run_python(self, code: str) -> SandboxResult:
        if not code.strip():
            raise ValueError("Sandbox requires non-empty Python code.")

        with tempfile.TemporaryDirectory(prefix="agent_playground_docker_") as temp_dir:
            workspace = Path(temp_dir)
            script_path = workspace / "main.py"
            script_path.write_text(code, encoding="utf-8")
            return self._run_workspace(workspace, script_path)

    def _run_workspace(self, workspace: Path, script_path: Path) -> SandboxResult:
        command = self._build_command(workspace)
        start = time.monotonic()
        try:
            completed = subprocess.run(
                command,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=self.timeout_seconds,
                shell=False,
            )
            elapsed = time.monotonic() - start
            return SandboxResult(
                stdout=completed.stdout,
                stderr=completed.stderr,
                exit_code=completed.returncode,
                elapsed_seconds=elapsed,
                artifacts=self._collect_artifacts(workspace, {script_path}),
            )
        except subprocess.TimeoutExpired as exc:
            elapsed = time.monotonic() - start
            return SandboxResult(
                stdout=self._coerce_output(exc.stdout),
                stderr=self._coerce_output(exc.stderr),
                exit_code=None,
                elapsed_seconds=elapsed,
                error=f"Docker Python execution timed out after {self.timeout_seconds} seconds.",
                artifacts=self._collect_artifacts(workspace, {script_path}),
            )
        except FileNotFoundError:
            elapsed = time.monotonic() - start
            return SandboxResult(
                stdout="",
                stderr="",
                exit_code=None,
                elapsed_seconds=elapsed,
                error=f"Docker executable not found: {self.docker_executable}",
                artifacts=[],
            )

    def _build_command(self, workspace: Path) -> list[str]:
        command = [
            self.docker_executable,
            "run",
            "--rm",
            "--workdir",
            "/workspace",
        ]
        if self.network_disabled:
            command.extend(["--network", "none"])
        if self.memory_limit:
            command.extend(["--memory", self.memory_limit])
        if self.cpus is not None:
            command.extend(["--cpus", str(self.cpus)])

        command.extend(
            [
                "--volume",
                f"{workspace.resolve()}:/workspace",
                self.image,
                "python",
                "/workspace/main.py",
            ]
        )
        return command

    @staticmethod
    def _coerce_output(value: bytes | str | None) -> str:
        if value is None:
            return ""
        if isinstance(value, bytes):
            return value.decode("utf-8", errors="replace")
        return value

    @staticmethod
    def _collect_artifacts(workspace: Path, excluded_paths: set[Path]) -> list[str]:
        artifacts: list[str] = []
        excluded = {path.resolve() for path in excluded_paths}
        for path in workspace.rglob("*"):
            if not path.is_file() or path.resolve() in excluded:
                continue
            artifacts.append(path.relative_to(workspace).as_posix())
        return sorted(artifacts)
