from __future__ import annotations

import argparse
import runpy

from agent_playground.agents.base import Agent
from agent_playground.models.providers import create_model_from_provider
from agent_playground.sandbox.docker import DockerSandbox
from agent_playground.sandbox.subprocess import SubprocessSandbox
from agent_playground.tools.python import PythonTool
from agent_playground.trace.html import export_trace_html
from agent_playground.trace.viewer import format_events, format_timeline, format_trace, load_trace


def main() -> None:
    parser = argparse.ArgumentParser(prog="agent-playground")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="Run a local script or ask one configured model.")
    run_parser.add_argument("target", help="Script path, or task text when --provider is set.")
    run_parser.add_argument("--provider", help="Provider name from config/providers.local.json.")
    run_parser.add_argument("--model", help="Explicit model name.")
    run_parser.add_argument("--model-alias", help="Model alias from provider config.")
    run_parser.add_argument("--config", default="config/providers.local.json", help="Provider config path.")
    run_parser.add_argument("--timeout", type=float, default=5.0, help="Python sandbox timeout in seconds.")
    run_parser.add_argument(
        "--sandbox",
        choices=["subprocess", "docker"],
        default="subprocess",
        help="Python sandbox backend for model-generated code.",
    )
    run_parser.add_argument(
        "--docker-image",
        default="python:3.11-slim",
        help="Docker image used when --sandbox docker is selected.",
    )

    trace_parser = subparsers.add_parser("trace", help="Print a JSON trace in a CLI-friendly format.")
    trace_parser.add_argument("path", help="Path to a JSON trace file.")
    trace_parser.add_argument("--timeline", action="store_true", help="Print only the trace timeline.")
    trace_parser.add_argument("--events", action="store_true", help="Print one line per structured event.")
    trace_parser.add_argument("--html", help="Write a static HTML trace viewer to this path.")

    view_parser = subparsers.add_parser("view-trace", help="Alias for trace.")
    view_parser.add_argument("path", help="Path to a JSON trace file.")
    view_parser.add_argument("--timeline", action="store_true", help="Print only the trace timeline.")
    view_parser.add_argument("--events", action="store_true", help="Print one line per structured event.")
    view_parser.add_argument("--html", help="Write a static HTML trace viewer to this path.")

    args = parser.parse_args()
    if args.command == "run":
        if args.provider:
            model = create_model_from_provider(
                args.provider,
                model=args.model,
                model_alias=args.model_alias,
                config_path=args.config,
            )
            agent = Agent(
                name="cli-agent",
                model=model,
                tools=[PythonTool(_create_sandbox(args))],
                system_prompt="When code should be executed, return JSON with action=run_python and code.",
            )
            run = agent.run(args.target)
            print(run.output.rstrip())
            print()
            run.trace.print_timeline()
        else:
            runpy.run_path(args.target, run_name="__main__")
    elif args.command in {"trace", "view-trace"}:
        trace = load_trace(args.path)
        if args.html:
            html_path = export_trace_html(trace, args.html)
            print(f"HTML trace written: {html_path}")
        elif args.timeline:
            print(format_timeline(trace))
        elif args.events:
            print(format_events(trace))
        else:
            print(format_trace(trace))


def _create_sandbox(args: argparse.Namespace) -> SubprocessSandbox | DockerSandbox:
    if args.sandbox == "docker":
        return DockerSandbox(image=args.docker_image, timeout_seconds=args.timeout)
    return SubprocessSandbox(timeout_seconds=args.timeout)


if __name__ == "__main__":
    main()
