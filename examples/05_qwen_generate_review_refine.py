from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent_playground import (
    Agent,
    ReviewTeam,
    create_model_from_provider,
    load_provider_config,
)

CONFIG_PATH = "config/providers.local.json"
PROVIDER = "bailian"


def main() -> None:
    _require_provider_setup(
        PROVIDER,
        CONFIG_PATH,
        required_model_aliases=["generator", "reviewer", "refiner"],
    )

    generator = Agent(
        name="qwen-generator",
        model=create_model_from_provider(
            PROVIDER,
            model_alias="generator",
            config_path=CONFIG_PATH,
            temperature=0.2,
        ),
        system_prompt=(
            "Generate the initial solution for the user's task. "
            "Return the answer directly. Include Python code and tests when useful."
        ),
        trace_dir=None,
    )
    reviewer = Agent(
        name="qwen-reviewer",
        model=create_model_from_provider(
            PROVIDER,
            model_alias="reviewer",
            config_path=CONFIG_PATH,
            temperature=0,
        ),
        system_prompt=(
            "Review the current output against the original task. "
            "Return only JSON with status, issues, suggestions, and reason. "
            "The status must be pass or fail."
        ),
        trace_dir=None,
    )
    refiner = Agent(
        name="qwen-refiner",
        model=create_model_from_provider(
            PROVIDER,
            model_alias="refiner",
            config_path=CONFIG_PATH,
            temperature=0.2,
        ),
        system_prompt=(
            "Refine the previous output using the reviewer feedback. "
            "Preserve correct parts and only change what is necessary."
        ),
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
    print(f"Rounds: {run.rounds}")
    print()
    print(run.output)
    print()
    run.trace.print_timeline()
    print()
    print(f"Trace JSON: {run.trace_path}")


def _require_provider_setup(
    provider: str,
    config_path: str,
    *,
    required_model_aliases: list[str],
) -> None:
    config = load_provider_config(provider, config_path=config_path)
    api_key = config.get("api_key")
    has_local_key = isinstance(api_key, str) and api_key and not api_key.startswith("replace-with-")
    if not has_local_key:
        raise SystemExit(f"Set api_key in {config_path}.")

    models = config.get("models")
    if not isinstance(models, dict):
        raise SystemExit(
            f"Add a models object to {config_path}. "
            "You can copy the structure from config/providers.example.json."
        )

    missing_aliases = [alias for alias in required_model_aliases if alias not in models]
    if missing_aliases:
        raise SystemExit(
            f"Missing model aliases in {config_path}: {', '.join(missing_aliases)}"
        )


if __name__ == "__main__":
    main()
