from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from agent_playground.sandbox.base import LOCAL_EXPERIMENTATION_NOTE, SandboxResult


class SubprocessSandbox:
    """Restricted subprocess sandbox for Phase 1.

    This runs model-generated Python in a separate Python process with an
    isolated working directory, minimal environment, and timeout. It is intended
    for local experimentation, not as a complete security boundary.
    """

    def __init__(
        self,
        *,
        timeout_seconds: float = 5.0,
        workspace: str | Path | None = None,
        python_executable: str | Path | None = None,
        network_disabled: bool = True,
    ) -> None:
        self.timeout_seconds = timeout_seconds
        self.workspace = Path(workspace) if workspace is not None else None
        self.python_executable = str(python_executable or sys.executable)
        self.network_disabled = network_disabled

    def run_python(self, code: str) -> SandboxResult:
        if not code.strip():
            raise ValueError("Sandbox requires non-empty Python code.")

        if self.workspace is None:
            with tempfile.TemporaryDirectory(prefix="agent_playground_") as temp_dir:
                return self._run_in_workspace(code, Path(temp_dir))

        self.workspace.mkdir(parents=True, exist_ok=True)
        return self._run_in_workspace(code, self.workspace)

    def describe(self) -> dict[str, object]:
        return {
            "backend": "subprocess",
            "isolation": "separate Python process with a guarded workspace",
            "workspace": "configured" if self.workspace is not None else "temporary",
            "timeout_seconds": self.timeout_seconds,
            "network_disabled": self.network_disabled,
            "environment": "minimal",
            "write_boundary": "common Python writes outside workspace are blocked",
            "note": LOCAL_EXPERIMENTATION_NOTE,
        }

    def _run_in_workspace(self, code: str, workspace: Path) -> SandboxResult:
        script_path = workspace / "main.py"
        runner_path = workspace / "_runner.py"
        script_path.write_text(code, encoding="utf-8")
        runner_path.write_text(_RUNNER_CODE, encoding="utf-8")
        metadata = self.describe()

        command = [self.python_executable, "-I", str(runner_path), str(script_path)]
        start = time.monotonic()
        try:
            completed = subprocess.run(
                command,
                cwd=workspace,
                env=self._minimal_env(network_disabled=self.network_disabled),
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
                error=None,
                artifacts=self._collect_artifacts(workspace, {script_path, runner_path}),
                metadata=metadata,
            )
        except subprocess.TimeoutExpired as exc:
            elapsed = time.monotonic() - start
            return SandboxResult(
                stdout=self._coerce_output(exc.stdout),
                stderr=self._coerce_output(exc.stderr),
                exit_code=None,
                elapsed_seconds=elapsed,
                error=f"Python execution timed out after {self.timeout_seconds} seconds.",
                artifacts=self._collect_artifacts(workspace, {script_path, runner_path}),
                metadata=metadata,
            )

    @staticmethod
    def _minimal_env(*, network_disabled: bool) -> dict[str, str]:
        env = {
            "PYTHONIOENCODING": "utf-8",
            "PYTHONUTF8": "1",
            "AGENT_PLAYGROUND_NETWORK_DISABLED": "1" if network_disabled else "0",
        }

        system_root = os.environ.get("SystemRoot")
        if system_root:
            env["SystemRoot"] = system_root

        path = os.environ.get("PATH")
        if path:
            env["PATH"] = path

        return env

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


_RUNNER_CODE = r"""
from __future__ import annotations

import builtins
import io
import os
import runpy
import socket
import sys
from pathlib import Path

ROOT = Path.cwd().resolve()
USER_SCRIPT = Path(sys.argv[1]).resolve()

_original_builtin_open = builtins.open
_original_io_open = io.open
_original_os_open = os.open
_original_path_open = Path.open
_original_path_write_text = Path.write_text
_original_path_write_bytes = Path.write_bytes
_original_path_mkdir = Path.mkdir
_original_path_unlink = Path.unlink
_original_socket_socket = socket.socket
_original_socket_create_connection = socket.create_connection


def _is_write_mode(mode: object) -> bool:
    if not isinstance(mode, str):
        return False
    return any(flag in mode for flag in ("w", "a", "x", "+"))


def _is_write_flag(flags: int) -> bool:
    write_flags = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
    return bool(flags & write_flags)


def _ensure_inside_workspace(file: object) -> None:
    if isinstance(file, int):
        return
    path = Path(file)
    resolved = path.resolve() if path.is_absolute() else (ROOT / path).resolve()
    try:
        resolved.relative_to(ROOT)
    except ValueError as exc:
        raise PermissionError(
            f"Sandbox blocked write outside workspace: {resolved}"
        ) from exc


def guarded_builtin_open(file: object, mode: str = "r", *args: object, **kwargs: object):
    if _is_write_mode(mode):
        _ensure_inside_workspace(file)
    return _original_builtin_open(file, mode, *args, **kwargs)


def guarded_io_open(file: object, mode: str = "r", *args: object, **kwargs: object):
    if _is_write_mode(mode):
        _ensure_inside_workspace(file)
    return _original_io_open(file, mode, *args, **kwargs)


def guarded_os_open(path: object, flags: int, *args: object, **kwargs: object):
    if _is_write_flag(flags):
        _ensure_inside_workspace(path)
    return _original_os_open(path, flags, *args, **kwargs)


def guarded_path_mkdir(self: Path, *args: object, **kwargs: object):
    _ensure_inside_workspace(self)
    return _original_path_mkdir(self, *args, **kwargs)


def guarded_path_open(self: Path, mode: str = "r", *args: object, **kwargs: object):
    if _is_write_mode(mode):
        _ensure_inside_workspace(self)
    return _original_path_open(self, mode, *args, **kwargs)


def guarded_path_write_text(self: Path, *args: object, **kwargs: object):
    _ensure_inside_workspace(self)
    return _original_path_write_text(self, *args, **kwargs)


def guarded_path_write_bytes(self: Path, *args: object, **kwargs: object):
    _ensure_inside_workspace(self)
    return _original_path_write_bytes(self, *args, **kwargs)


def guarded_path_unlink(self: Path, *args: object, **kwargs: object):
    _ensure_inside_workspace(self)
    return _original_path_unlink(self, *args, **kwargs)


class GuardedSocket(socket.socket):
    def connect(self, address: object) -> None:
        _ensure_network_allowed()
        return super().connect(address)

    def connect_ex(self, address: object) -> int:
        _ensure_network_allowed()
        return super().connect_ex(address)


def guarded_create_connection(*args: object, **kwargs: object):
    _ensure_network_allowed()
    return _original_socket_create_connection(*args, **kwargs)


def _ensure_network_allowed() -> None:
    if os.environ.get("AGENT_PLAYGROUND_NETWORK_DISABLED", "1") == "1":
        raise PermissionError("Sandbox blocked network access.")


builtins.open = guarded_builtin_open
io.open = guarded_io_open
os.open = guarded_os_open
Path.open = guarded_path_open
Path.write_text = guarded_path_write_text
Path.write_bytes = guarded_path_write_bytes
Path.mkdir = guarded_path_mkdir
Path.unlink = guarded_path_unlink
socket.socket = GuardedSocket
socket.create_connection = guarded_create_connection

runpy.run_path(str(USER_SCRIPT), run_name="__main__")
"""
