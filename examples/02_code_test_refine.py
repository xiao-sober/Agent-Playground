from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent_playground import Agent, FakeModelAdapter, PythonTool, SubprocessSandbox
from agent_playground.trace.viewer import format_trace


def main() -> None:
    model = FakeModelAdapter(
        """```python
def is_even(value: int) -> bool:
    return value % 2 == 0

assert is_even(2)
assert not is_even(3)
print("tests passed")
```"""
    )
    agent = Agent(
        name="single-agent-tester",
        model=model,
        tools=[PythonTool(SubprocessSandbox(timeout_seconds=3))],
        trace_dir="traces",
    )

    run = agent.run("Write a small Python function and run its tests.")
    print(run.output.rstrip())
    print()
    print(format_trace(run.trace))


if __name__ == "__main__":
    main()
