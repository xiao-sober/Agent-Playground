from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent_playground import Agent, FakeModelAdapter, ReviewTeam


def main() -> None:
    generator = Agent(
        name="generator",
        model=FakeModelAdapter(
            """def is_prime(n):
    return n > 1
"""
        ),
        system_prompt="Generate the initial solution for the user's task.",
        trace_dir=None,
    )
    reviewer = Agent(
        name="reviewer",
        model=FakeModelAdapter(
            [
                """{
  "status": "fail",
  "issues": ["The function returns True for composite numbers like 4."],
  "suggestions": ["Check divisibility from 2 through sqrt(n)."],
  "reason": "Prime checks must reject composite numbers."
}""",
                """{
  "status": "pass",
  "issues": [],
  "suggestions": [],
  "reason": "The refined solution handles small numbers and composites."
}""",
            ]
        ),
        system_prompt="Review the solution and return structured JSON feedback.",
        trace_dir=None,
    )
    refiner = Agent(
        name="refiner",
        model=FakeModelAdapter(
            """def is_prime(n: int) -> bool:
    if n < 2:
        return False
    for divisor in range(2, int(n ** 0.5) + 1):
        if n % divisor == 0:
            return False
    return True

assert not is_prime(1)
assert is_prime(2)
assert is_prime(13)
assert not is_prime(21)
"""
        ),
        system_prompt="Refine the previous solution based on reviewer feedback.",
        trace_dir=None,
    )

    team = ReviewTeam(
        generator=generator,
        reviewer=reviewer,
        refiner=refiner,
        max_rounds=3,
        trace_dir="traces",
    )
    run = team.run(
        "Write a Python function that checks whether a number is prime, include tests, "
        "and refine it if the reviewer finds problems."
    )

    print(f"Status: {run.status}")
    print()
    print(run.output)
    print("Trace timeline:")
    run.trace.print_timeline()
    print()
    print(f"Trace JSON: {run.trace_path}")


if __name__ == "__main__":
    main()
