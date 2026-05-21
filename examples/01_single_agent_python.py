from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent_playground import Agent, FakeModelAdapter, PythonTool, SubprocessSandbox
from agent_playground.trace.viewer import format_trace


def main() -> None:
    model = FakeModelAdapter(
        """```python
total = sum(range(1, 6))
print(f"sum={total}")
```"""
    )
    sandbox = SubprocessSandbox(timeout_seconds=3)
    agent = Agent(
        name="example-agent",
        model=model,
        tools=[PythonTool(sandbox=sandbox)],
        trace_dir="traces",
    )

    run = agent.run("Write and run Python code that sums the numbers 1 through 5.")
    print(run.output_text.rstrip())
    print()
    print(format_trace(run.trace))
    print()
    print(f"Trace JSON: {run.trace_path}")


if __name__ == "__main__":
    main()
