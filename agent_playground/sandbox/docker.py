from __future__ import annotations

import os
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

from agent_playground.sandbox.base import LOCAL_EXPERIMENTATION_NOTE, SandboxResult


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
        workspace: str | Path | None = None,
        memory_limit: str | None = "256m",
        cpus: float | None = 1.0,
        pids_limit: int | None = 64,
        network_disabled: bool = True,
        read_only_root: bool = True,
        tmpfs: tuple[str, ...] = ("/tmp:rw,nosuid,nodev,size=64m",),
        user: str | None = None,
        docker_executable: str = "docker",
    ) -> None:
        self.image = image
        self.timeout_seconds = timeout_seconds
        self.workspace = Path(workspace) if workspace is not None else None
        self.memory_limit = memory_limit
        self.cpus = cpus
        self.pids_limit = pids_limit
        self.network_disabled = network_disabled
        self.read_only_root = read_only_root
        self.tmpfs = tmpfs
        self.user = user if user is not None else self._default_container_user()
        self.docker_executable = docker_executable

    def run_python(self, code: str) -> SandboxResult:
        if not code.strip():
            raise ValueError("Sandbox requires non-empty Python code.")

        if self.workspace is None:
            with tempfile.TemporaryDirectory(prefix="agent_playground_docker_") as temp_dir:
                return self._run_in_workspace(code, Path(temp_dir))

        self.workspace.mkdir(parents=True, exist_ok=True)
        return self._run_in_workspace(code, self.workspace)

    def describe(self) -> dict[str, object]:
        return {
            "backend": "docker",
            "image": self.image,
            "workspace": "configured" if self.workspace is not None else "temporary",
            "timeout_seconds": self.timeout_seconds,
            "network_disabled": self.network_disabled,
            "memory_limit": self.memory_limit,
            "cpus": self.cpus,
            "pids_limit": self.pids_limit,
            "read_only_root": self.read_only_root,
            "tmpfs": list(self.tmpfs),
            "cap_drop": "ALL",
            "security_opt": "no-new-privileges",
            "note": LOCAL_EXPERIMENTATION_NOTE,
        }

    def _run_in_workspace(self, code: str, workspace: Path) -> SandboxResult:
        script_path = workspace / "main.py"
        script_path.write_text(code, encoding="utf-8")

        container_name = f"agent-playground-{uuid.uuid4().hex}"
        command = self._build_command(workspace, container_name)
        metadata = self.describe()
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
            error = None
            if completed.returncode == 125:
                error = "Docker failed before Python code started."

            return SandboxResult(
                stdout=completed.stdout,
                stderr=completed.stderr,
                exit_code=completed.returncode,
                elapsed_seconds=elapsed,
                error=error,
                artifacts=self._collect_artifacts(workspace, {script_path}),
                metadata=metadata,
            )
        except subprocess.TimeoutExpired as exc:
            elapsed = time.monotonic() - start
            cleanup_error = self._remove_container(container_name)
            error = f"Docker Python execution timed out after {self.timeout_seconds} seconds."
            if cleanup_error:
                error = f"{error} Container cleanup failed: {cleanup_error}"
            return SandboxResult(
                stdout=self._coerce_output(exc.stdout),
                stderr=self._coerce_output(exc.stderr),
                exit_code=None,
                elapsed_seconds=elapsed,
                error=error,
                artifacts=self._collect_artifacts(workspace, {script_path}),
                metadata=metadata,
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
                metadata=metadata,
            )

    def _build_command(self, workspace: Path, container_name: str = "agent-playground-test") -> list[str]:
        command = [
            self.docker_executable,
            "run",
            "--rm",
            "--name",
            container_name,
            "--workdir",
            "/workspace",
        ]
        if self.network_disabled:
            command.extend(["--network", "none"])
        if self.memory_limit:
            command.extend(["--memory", self.memory_limit])
        if self.cpus is not None:
            command.extend(["--cpus", str(self.cpus)])
        if self.pids_limit is not None:
            command.extend(["--pids-limit", str(self.pids_limit)])
        if self.read_only_root:
            command.append("--read-only")
        for mount in self.tmpfs:
            command.extend(["--tmpfs", mount])
        if self.user:
            command.extend(["--user", self.user])

        command.extend(
            [
                "--cap-drop",
                "ALL",
                "--security-opt",
                "no-new-privileges",
                "--env",
                "HOME=/workspace",
                "--env",
                "PYTHONDONTWRITEBYTECODE=1",
                "--env",
                "PYTHONIOENCODING=utf-8",
                "--env",
                "PYTHONUTF8=1",
            ]
        )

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

    def _remove_container(self, container_name: str) -> str | None:
        try:
            completed = subprocess.run(
                [self.docker_executable, "rm", "-f", container_name],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=5,
                shell=False,
            )
        except Exception as exc:  # pragma: no cover - defensive cleanup path
            return str(exc)

        if completed.returncode != 0:
            return completed.stderr.strip() or completed.stdout.strip()
        return None

    @staticmethod
    def _default_container_user() -> str | None:
        if os.name == "nt" or not hasattr(os, "getuid") or not hasattr(os, "getgid"):
            return None
        return f"{os.getuid()}:{os.getgid()}"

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
