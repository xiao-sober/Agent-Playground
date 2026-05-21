from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent_playground import (
    Agent,
    PythonTool,
    SubprocessSandbox,
    create_model_from_provider,
    load_provider_config,
)


def main() -> None:
    _require_provider_key("bailian", "config/providers.local.json")
    model = create_model_from_provider(
        "bailian",
        model="qwen3.6-plus",
        config_path="config/providers.local.json",
        temperature=0.2,
    )
    agent = Agent(
        name="qwen-coder",
        model=model,
        tools=[PythonTool(SubprocessSandbox(timeout_seconds=5))],
        system_prompt=(
            "You are a careful Python coding assistant. "
            "When asked to run code, return one fenced Python code block."
        ),
        trace_dir="traces",
    )

    run = agent.run(
        "Write Python code that computes the first 8 Fibonacci numbers and prints them."
    )
    print(run.output.rstrip())
    print()
    run.trace.print_timeline()
    print()
    print(f"Trace JSON: {run.trace_path}")


def _require_provider_key(provider: str, config_path: str) -> None:
    config = load_provider_config(provider, config_path=config_path)
    api_key = config.get("api_key")
    has_local_key = isinstance(api_key, str) and api_key and not api_key.startswith("replace-with-")
    if not has_local_key:
        raise SystemExit(f"Set api_key in {config_path}.")


if __name__ == "__main__":
    main()
