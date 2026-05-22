from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent_playground import Agent, FakeModelAdapter, ReviewTeam
from agent_playground.trace.html import export_trace_html
from agent_playground.trace.viewer import format_events, format_timeline, format_trace


def main() -> None:
    generator = Agent("generator", FakeModelAdapter("def add(a, b):\n    return a - b"), trace_dir=None)
    reviewer = Agent(
        "reviewer",
        FakeModelAdapter(
            [
                (
                    '{"status": "fail", "issues": ["add subtracts instead of adding"], '
                    '"suggestions": ["return a + b"], "reason": "The implementation is incorrect."}'
                ),
                '{"status": "pass", "issues": [], "suggestions": [], "reason": "The fix is correct."}',
            ]
        ),
        trace_dir=None,
    )
    refiner = Agent("refiner", FakeModelAdapter("def add(a, b):\n    return a + b"), trace_dir=None)

    team = ReviewTeam(
        generator=generator,
        reviewer=reviewer,
        refiner=refiner,
        max_rounds=2,
        trace_dir="traces",
    )
    run = team.run("Implement add(a, b).")
    html_path = export_trace_html(run.trace, "traces/trace-readability.html")

    print("Timeline")
    print(format_timeline(run.trace))
    print()
    print("Summary")
    print(format_trace(run.trace))
    print()
    print("Events")
    print(format_events(run.trace))
    print()
    print(f"Trace JSON: {run.trace_path}")
    print(f"Trace HTML: {html_path}")


if __name__ == "__main__":
    main()
