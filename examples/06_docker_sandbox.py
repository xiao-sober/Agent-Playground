from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent_playground import Agent, DockerSandbox, FakeModelAdapter, PythonTool
from agent_playground.trace.viewer import format_trace


def main() -> None:
    model = FakeModelAdapter(
        """```python
from pathlib import Path

Path("docker-answer.txt").write_text("created in Docker", encoding="utf-8")
print("hello from docker sandbox")
```"""
    )
    sandbox = DockerSandbox(image="python:3.11-slim", timeout_seconds=5)
    agent = Agent(
        name="docker-agent",
        model=model,
        tools=[PythonTool(sandbox=sandbox)],
        trace_dir="traces",
    )

    run = agent.run("Write and run a tiny Python program in Docker.")
    print(run.output_text.rstrip())
    print()
    print(format_trace(run.trace))
    print()
    print(f"Trace JSON: {run.trace_path}")


if __name__ == "__main__":
    main()
