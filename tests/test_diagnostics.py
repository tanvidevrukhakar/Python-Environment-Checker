"""Unit tests for system diagnostic checks."""

from __future__ import annotations

import os
import subprocess
from collections import namedtuple
from pathlib import Path
from unittest.mock import patch

from python_env_checker.diagnostics import (
    check_config_paths,
    check_dependencies,
    check_developer_tools,
    check_disk_space,
    check_environment_variables,
    check_python_version,
    run_all_diagnostics,
    validate_config_path,
)
from python_env_checker.reports import CheckStatus

DiskUsage = namedtuple("DiskUsage", ["total", "used", "free"])


def test_check_python_version_pass() -> None:
    result = check_python_version(min_version=(3, 0))
    assert result.status == CheckStatus.PASS
    assert "Python" in result.message


def test_check_python_version_fail() -> None:
    result = check_python_version(min_version=(99, 0))
    assert result.status == CheckStatus.FAIL
    assert "below the minimum required version" in result.message


def test_check_disk_space_pass(tmp_path: Path) -> None:
    gb = 1024**3
    fake_usage = DiskUsage(total=100 * gb, used=50 * gb, free=50 * gb)
    with patch("python_env_checker.diagnostics.shutil.disk_usage", return_value=fake_usage):
        result = check_disk_space(target_path=tmp_path, min_free_gb=1.0, warn_free_gb=5.0)
    assert result.status == CheckStatus.PASS
    assert result.details["free_gb"] == 50.0


def test_check_disk_space_warning_and_fail(tmp_path: Path) -> None:
    gb = 1024**3
    low_usage = DiskUsage(total=100 * gb, used=97 * gb, free=3 * gb)
    with patch("python_env_checker.diagnostics.shutil.disk_usage", return_value=low_usage):
        warn_result = check_disk_space(target_path=tmp_path, min_free_gb=1.0, warn_free_gb=5.0)
    assert warn_result.status == CheckStatus.WARN

    critical_usage = DiskUsage(total=100 * gb, used=99.5 * gb, free=int(0.5 * gb))
    with patch("python_env_checker.diagnostics.shutil.disk_usage", return_value=critical_usage):
        fail_result = check_disk_space(target_path=tmp_path, min_free_gb=1.0, warn_free_gb=5.0)
    assert fail_result.status == CheckStatus.FAIL


def test_check_environment_variables(monkeypatch) -> None:
    monkeypatch.setenv("TEST_REQUIRED_VAR", "ok")
    monkeypatch.delenv("TEST_MISSING_VAR", raising=False)
    monkeypatch.delenv("TEST_OPTIONAL_VAR", raising=False)

    results = check_environment_variables(
        required_vars=["TEST_REQUIRED_VAR", "TEST_MISSING_VAR"],
        optional_vars=["TEST_OPTIONAL_VAR"],
    )

    by_name = {c.name: c for c in results}
    assert by_name["Env: TEST_REQUIRED_VAR"].status == CheckStatus.PASS
    assert by_name["Env: TEST_MISSING_VAR"].status == CheckStatus.FAIL
    assert by_name["Env: TEST_OPTIONAL_VAR"].status == CheckStatus.WARN


def test_check_developer_tools_success() -> None:
    completed = subprocess.CompletedProcess(
        args=["git", "--version"],
        returncode=0,
        stdout="git version 2.45.0\n",
        stderr="",
    )
    with (
        patch("python_env_checker.diagnostics.shutil.which", return_value="C:/Git/cmd/git.exe"),
        patch("python_env_checker.diagnostics.subprocess.run", return_value=completed),
    ):
        results = check_developer_tools(tools=("git",))

    assert len(results) == 1
    assert results[0].status == CheckStatus.PASS
    assert "git version 2.45.0" in results[0].message


def test_check_developer_tools_missing_tool() -> None:
    with patch("python_env_checker.diagnostics.shutil.which", return_value=None):
        results = check_developer_tools(tools=("nonexistent_git_tool", "missing_pip"))

    assert len(results) == 2
    assert all(check.status == CheckStatus.FAIL for check in results)
    assert "not found on PATH" in results[0].message


def test_check_developer_tools_execution_failure() -> None:
    failed = subprocess.CompletedProcess(
        args=["pip", "--version"],
        returncode=1,
        stdout="",
        stderr="pip error",
    )
    with (
        patch("python_env_checker.diagnostics.shutil.which", return_value="C:/Python/pip.exe"),
        patch("python_env_checker.diagnostics.subprocess.run", return_value=failed),
    ):
        results = check_developer_tools(tools=("pip",))

    assert results[0].status == CheckStatus.FAIL
    assert "exit code 1" in results[0].message


def test_check_dependencies_present_and_missing() -> None:
    results = check_dependencies(required_packages=("json", "definitely_missing_pkg_12345"))
    assert results[0].status == CheckStatus.PASS
    assert results[1].status == CheckStatus.FAIL
    assert "missing" in results[1].message.lower()


def test_validate_and_check_malformed_config_paths(tmp_path: Path) -> None:
    existing_file = tmp_path / "config.toml"
    existing_file.write_text("key = 'value'\n", encoding="utf-8")
    missing_file = tmp_path / "does_not_exist.toml"

    malformed_samples = [
        "",
        "   ",
        "bad\x00path",
        "C:\\invalid<dir\\file.txt",
        "folder|name",
        "bad:colon:path",
    ]
    for sample in malformed_samples:
        is_valid, reason = validate_config_path(sample)
        assert not is_valid, f"Expected malformed path to fail validation: {sample!r}"
        assert reason

    checks = check_config_paths(
        paths=[str(existing_file), str(missing_file), "bad<path", ""]
    )
    assert checks[0].status == CheckStatus.PASS
    assert checks[1].status == CheckStatus.FAIL
    assert checks[1].details["exists"] is False
    assert checks[2].status == CheckStatus.FAIL
    assert checks[2].details["malformed"] is True
    assert checks[3].status == CheckStatus.FAIL
    assert checks[3].details["malformed"] is True


def test_run_all_diagnostics_successful(tmp_path: Path, monkeypatch) -> None:
    gb = 1024**3
    fake_usage = DiskUsage(total=200 * gb, used=50 * gb, free=150 * gb)
    completed = subprocess.CompletedProcess(
        args=["tool", "--version"],
        returncode=0,
        stdout="tool 1.0.0\n",
        stderr="",
    )
    home_var = "USERPROFILE" if os.name == "nt" else "HOME"
    monkeypatch.setenv("PATH", "C:\\Python;C:\\Git")
    monkeypatch.setenv(home_var, str(tmp_path))
    monkeypatch.setenv("VIRTUAL_ENV", str(tmp_path / ".venv"))
    monkeypatch.setenv("PYTHONPATH", str(tmp_path))

    with (
        patch("python_env_checker.diagnostics.shutil.disk_usage", return_value=fake_usage),
        patch("python_env_checker.diagnostics.shutil.which", return_value="C:/bin/tool.exe"),
        patch("python_env_checker.diagnostics.subprocess.run", return_value=completed),
    ):
        report = run_all_diagnostics(
            min_python=(3, 9),
            disk_path=tmp_path,
            tools=("git", "pip"),
            required_packages=("json",),
            config_paths=[str(tmp_path)],
        )

    assert report.overall_status == CheckStatus.PASS
    assert report.exit_code == 0
    assert report.summary["failed"] == 0
