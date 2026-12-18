"""Unit tests for human-readable and JSON report generation."""

from __future__ import annotations

import json
from pathlib import Path

from python_env_checker.reports import (
    CheckStatus,
    DiagnosticCheck,
    DiagnosticReport,
    format_human_report,
    format_json_report,
    save_report,
)


def _sample_report(strict: bool = False) -> DiagnosticReport:
    return DiagnosticReport(
        timestamp="2026-12-17T10:00:00+00:00",
        hostname="dev-workstation",
        os_info="Windows-11",
        python_executable="C:\\Python\\python.exe",
        strict=strict,
        checks=[
            DiagnosticCheck(
                name="Python Version",
                category="Runtime",
                status=CheckStatus.PASS,
                message="Python 3.12.0 detected.",
                details={"version": "3.12.0"},
            ),
            DiagnosticCheck(
                name="Env: VIRTUAL_ENV",
                category="Environment Variables",
                status=CheckStatus.WARN,
                message="Optional environment variable 'VIRTUAL_ENV' is not set.",
            ),
        ],
    )


def test_json_report_generation() -> None:
    report = _sample_report()
    raw_json = format_json_report(report)
    parsed = json.loads(raw_json)

    assert parsed["timestamp"] == "2026-12-17T10:00:00+00:00"
    assert parsed["system"]["hostname"] == "dev-workstation"
    assert parsed["overall_status"] == "WARN"
    assert parsed["exit_code"] == 0
    assert parsed["summary"] == {
        "total": 2,
        "passed": 1,
        "warnings": 1,
        "failed": 0,
    }
    assert len(parsed["checks"]) == 2
    assert parsed["checks"][0]["status"] == "PASS"
    assert parsed["checks"][1]["status"] == "WARN"


def test_human_report_formatting() -> None:
    report = _sample_report()
    text = format_human_report(report, use_color=False)

    assert "Python Environment Diagnostic Report" in text
    assert "[PASS] Python Version: Python 3.12.0 detected." in text
    assert "[WARN] Env: VIRTUAL_ENV" in text
    assert "Total: 2 | Passed: 1 | Warnings: 1 | Failed: 0" in text
    assert "exit code: 0" in text


def test_strict_mode_and_failure_exit_codes() -> None:
    warn_report_strict = _sample_report(strict=True)
    assert warn_report_strict.overall_status == CheckStatus.WARN
    assert warn_report_strict.exit_code == 1

    fail_report = _sample_report(strict=False)
    fail_report.checks.append(
        DiagnosticCheck(
            name="Tool: git",
            category="Developer Tools",
            status=CheckStatus.FAIL,
            message="Developer tool 'git' was not found on PATH.",
        )
    )
    assert fail_report.overall_status == CheckStatus.FAIL
    assert fail_report.exit_code == 1


def test_save_report(tmp_path: Path) -> None:
    output_file = tmp_path / "nested" / "report.json"
    saved = save_report('{"ok": true}', output_file)
    assert saved.exists()
    assert saved.read_text(encoding="utf-8") == '{"ok": true}'
