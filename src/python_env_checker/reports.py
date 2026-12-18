"""Report data models and formatters for Python Environment Checker."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any


class CheckStatus(str, Enum):
    """Possible outcomes for an individual diagnostic check."""

    PASS = "PASS"
    WARN = "WARN"
    FAIL = "FAIL"


@dataclass
class DiagnosticCheck:
    """Represents the result of a single diagnostic check."""

    name: str
    category: str
    status: CheckStatus
    message: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Convert the diagnostic check into a JSON-serializable dictionary."""
        return {
            "name": self.name,
            "category": self.category,
            "status": self.status.value,
            "message": self.message,
            "details": self.details,
        }


@dataclass
class DiagnosticReport:
    """Aggregates all diagnostic checks and overall environment status."""

    timestamp: str
    hostname: str
    os_info: str
    python_executable: str
    checks: list[DiagnosticCheck] = field(default_factory=list)
    strict: bool = False

    @property
    def summary(self) -> dict[str, int]:
        """Count how many checks passed, warned, or failed."""
        passed = sum(1 for c in self.checks if c.status == CheckStatus.PASS)
        warnings = sum(1 for c in self.checks if c.status == CheckStatus.WARN)
        failed = sum(1 for c in self.checks if c.status == CheckStatus.FAIL)
        return {
            "total": len(self.checks),
            "passed": passed,
            "warnings": warnings,
            "failed": failed,
        }

    @property
    def overall_status(self) -> CheckStatus:
        """Return the highest-severity status across all checks."""
        if any(c.status == CheckStatus.FAIL for c in self.checks):
            return CheckStatus.FAIL
        if any(c.status == CheckStatus.WARN for c in self.checks):
            return CheckStatus.WARN
        return CheckStatus.PASS

    @property
    def exit_code(self) -> int:
        """Return 0 for a healthy environment, or 1 if checks failed.

        In strict mode, warnings are also treated as failures (exit code 1).
        """
        status = self.overall_status
        if status == CheckStatus.FAIL:
            return 1
        if status == CheckStatus.WARN and self.strict:
            return 1
        return 0

    def to_dict(self) -> dict[str, Any]:
        """Convert the full report into a JSON-serializable dictionary."""
        return {
            "timestamp": self.timestamp,
            "system": {
                "hostname": self.hostname,
                "os": self.os_info,
                "python_executable": self.python_executable,
            },
            "overall_status": self.overall_status.value,
            "strict_mode": self.strict,
            "exit_code": self.exit_code,
            "summary": self.summary,
            "checks": [check.to_dict() for check in self.checks],
        }


# ANSI color codes used only when color output is enabled.
_ANSI_COLORS = {
    CheckStatus.PASS: "\033[32m",  # Green
    CheckStatus.WARN: "\033[33m",  # Yellow
    CheckStatus.FAIL: "\033[31m",  # Red
}
_ANSI_RESET = "\033[0m"
_ANSI_BOLD = "\033[1m"


def _format_status_badge(status: CheckStatus, use_color: bool) -> str:
    """Format a status label such as [PASS], optionally wrapped in ANSI color."""
    badge = f"[{status.value}]"
    if not use_color:
        return badge
    return f"{_ANSI_COLORS[status]}{badge}{_ANSI_RESET}"


def format_human_report(report: DiagnosticReport, use_color: bool = False) -> str:
    """Render a DiagnosticReport as a clean, human-readable text report."""
    lines: list[str] = []
    title = "Python Environment Diagnostic Report"
    separator = "=" * len(title)

    if use_color:
        lines.append(f"{_ANSI_BOLD}{title}{_ANSI_RESET}")
    else:
        lines.append(title)
    lines.append(separator)
    lines.append(f"Timestamp : {report.timestamp}")
    lines.append(f"Hostname  : {report.hostname}")
    lines.append(f"OS        : {report.os_info}")
    lines.append(f"Python    : {report.python_executable}")
    lines.append("")

    # Group checks by category while preserving order of first appearance.
    categories: dict[str, list[DiagnosticCheck]] = {}
    for check in report.checks:
        categories.setdefault(check.category, []).append(check)

    for category, checks in categories.items():
        lines.append(f"--- {category} ---")
        for check in checks:
            badge = _format_status_badge(check.status, use_color)
            lines.append(f"  {badge} {check.name}: {check.message}")
            if check.details:
                for key, value in check.details.items():
                    lines.append(f"      - {key}: {value}")
        lines.append("")

    summary = report.summary
    overall_badge = _format_status_badge(report.overall_status, use_color)
    lines.append("Summary")
    lines.append("-------")
    lines.append(
        f"Total: {summary['total']} | "
        f"Passed: {summary['passed']} | "
        f"Warnings: {summary['warnings']} | "
        f"Failed: {summary['failed']}"
    )
    lines.append(f"Overall Status: {overall_badge} (exit code: {report.exit_code})")

    if report.exit_code == 0:
        if summary["warnings"] > 0:
            lines.append(
                "Result: Diagnostics completed with warnings, "
                "but no critical errors were found."
            )
        else:
            lines.append("Result: All environment diagnostics passed successfully.")
    else:
        lines.append(
            "Result: Environment diagnostics detected issues that require attention."
        )

    return "\n".join(lines)


def format_json_report(report: DiagnosticReport, indent: int = 2) -> str:
    """Serialize a DiagnosticReport into a formatted JSON string."""
    return json.dumps(report.to_dict(), indent=indent)


def save_report(content: str, output_path: str | Path) -> Path:
    """Write report content to disk, creating parent directories if needed."""
    destination = Path(output_path).expanduser()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(content, encoding="utf-8")
    return destination
