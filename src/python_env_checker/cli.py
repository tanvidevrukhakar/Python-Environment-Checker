"""Command-line interface for Python Environment Checker."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Sequence

from python_env_checker import __version__
from python_env_checker.diagnostics import run_all_diagnostics
from python_env_checker.reports import (
    format_human_report,
    format_json_report,
    save_report,
)


def parse_min_python(value: str) -> tuple[int, int]:
    """Parse a MAJOR.MINOR Python version string such as '3.9'."""
    parts = value.strip().split(".")
    if len(parts) != 2:
        raise argparse.ArgumentTypeError(
            f"Invalid Python version '{value}'. Expected MAJOR.MINOR (e.g., 3.9)."
        )
    try:
        major = int(parts[0])
        minor = int(parts[1])
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"Invalid Python version '{value}'. Major and minor must be integers."
        ) from exc

    if major < 0 or minor < 0:
        raise argparse.ArgumentTypeError(
            f"Invalid Python version '{value}'. Version numbers must be non-negative."
        )
    return (major, minor)


def build_parser() -> argparse.ArgumentParser:
    """Create and configure the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="pyenv-check",
        description=(
            "Inspect your Python development environment and generate "
            "human-readable or JSON diagnostic reports."
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    parser.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="Output report format (default: text).",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=str,
        default=None,
        help="Optional file path to save the generated diagnostic report.",
    )
    parser.add_argument(
        "--min-python",
        type=parse_min_python,
        default=(3, 9),
        help="Minimum required Python version in MAJOR.MINOR format (default: 3.9).",
    )
    parser.add_argument(
        "--disk-path",
        type=str,
        default=".",
        help="Directory or drive path to check for free disk space (default: '.').",
    )
    parser.add_argument(
        "--min-disk-gb",
        type=float,
        default=1.0,
        help="Minimum required free disk space in GB before failing (default: 1.0).",
    )
    parser.add_argument(
        "--warn-disk-gb",
        type=float,
        default=5.0,
        help="Free disk space threshold in GB for warnings (default: 5.0).",
    )
    parser.add_argument(
        "--tool",
        action="append",
        dest="tools",
        default=None,
        help="Developer CLI tool to verify (repeatable; default: git, pip).",
    )
    parser.add_argument(
        "--require-package",
        action="append",
        dest="packages",
        default=None,
        help="Required Python package to verify (repeatable; default: pip).",
    )
    parser.add_argument(
        "--env-var",
        action="append",
        dest="env_vars",
        default=None,
        help="Additional required environment variable to verify (repeatable).",
    )
    parser.add_argument(
        "--path",
        action="append",
        dest="paths",
        default=None,
        help=(
            "Required configuration file or directory path to verify "
            "(repeatable; defaults to current directory)."
        ),
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat warnings as failures (returns non-zero exit code).",
    )
    parser.add_argument(
        "--no-color",
        action="store_true",
        help="Disable ANSI color formatting in text output.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point returning 0 on success or non-zero on failure."""
    parser = build_parser()
    args = parser.parse_args(argv)

    default_home_var = "USERPROFILE" if os.name == "nt" else "HOME"
    required_env_vars: list[str] = ["PATH", default_home_var]
    if args.env_vars:
        for var in args.env_vars:
            if var not in required_env_vars:
                required_env_vars.append(var)

    tools = tuple(args.tools) if args.tools is not None else ("git", "pip")
    packages = tuple(args.packages) if args.packages is not None else ("pip",)
    config_paths = args.paths if args.paths is not None else [str(Path.cwd())]

    report = run_all_diagnostics(
        min_python=args.min_python,
        disk_path=args.disk_path,
        min_free_gb=args.min_disk_gb,
        warn_free_gb=args.warn_disk_gb,
        required_env_vars=required_env_vars,
        tools=tools,
        required_packages=packages,
        config_paths=config_paths,
        strict=args.strict,
    )

    if args.format == "json":
        rendered = format_json_report(report)
    else:
        use_color = (not args.no_color) and sys.stdout.isatty()
        rendered = format_human_report(report, use_color=use_color)

    print(rendered)

    if args.output is not None:
        try:
            saved_path = save_report(rendered, args.output)
            print(f"\nReport saved to: {saved_path}", file=sys.stderr)
        except OSError as exc:
            print(
                f"\nError: Could not save report to '{args.output}': {exc}",
                file=sys.stderr,
            )
            return 1

    return report.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
