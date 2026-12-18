"""Unit tests for the command-line interface."""

from __future__ import annotations

import json
import os
import subprocess
from collections import namedtuple
from pathlib import Path
from unittest.mock import patch

import pytest

from python_env_checker import cli

DiskUsage = namedtuple("DiskUsage", ["total", "used", "free"])


def _mock_healthy_environment(tmp_path: Path, monkeypatch) -> None:
    home_var = "USERPROFILE" if os.name == "nt" else "HOME"
    monkeypatch.setenv("PATH", "C:\\Python;C:\\Git")
    monkeypatch.setenv(home_var, str(tmp_path))
    monkeypatch.setenv("VIRTUAL_ENV", str(tmp_path / ".venv"))
    monkeypatch.setenv("PYTHONPATH", str(tmp_path))


def test_cli_successful_json_and_output_file(tmp_path: Path, monkeypatch, capsys) -> None:
    _mock_healthy_environment(tmp_path, monkeypatch)
    gb = 1024**3
    fake_usage = DiskUsage(total=200 * gb, used=50 * gb, free=150 * gb)
    completed = subprocess.CompletedProcess(
        args=["tool", "--version"],
        returncode=0,
        stdout="tool 2.0.0\n",
        stderr="",
    )
    output_file = tmp_path / "diag.json"

    with (
        patch("python_env_checker.diagnostics.shutil.disk_usage", return_value=fake_usage),
        patch("python_env_checker.diagnostics.shutil.which", return_value="C:/bin/tool.exe"),
        patch("python_env_checker.diagnostics.subprocess.run", return_value=completed),
    ):
        exit_code = cli.main(
            [
                "--format",
                "json",
                "--output",
                str(output_file),
                "--require-package",
                "json",
                "--path",
                str(tmp_path),
            ]
        )

    assert exit_code == 0
    captured = capsys.readouterr()
    data = json.loads(captured.out)
    assert data["overall_status"] == "PASS"
    assert data["exit_code"] == 0
    assert output_file.exists()
    assert json.loads(output_file.read_text(encoding="utf-8"))["overall_status"] == "PASS"


def test_cli_missing_dependency_returns_nonzero(tmp_path: Path, monkeypatch) -> None:
    _mock_healthy_environment(tmp_path, monkeypatch)
    gb = 1024**3
    fake_usage = DiskUsage(total=200 * gb, used=50 * gb, free=150 * gb)
    completed = subprocess.CompletedProcess(
        args=["tool", "--version"],
        returncode=0,
        stdout="tool 2.0.0\n",
        stderr="",
    )

    with (
        patch("python_env_checker.diagnostics.shutil.disk_usage", return_value=fake_usage),
        patch("python_env_checker.diagnostics.shutil.which", return_value="C:/bin/tool.exe"),
        patch("python_env_checker.diagnostics.subprocess.run", return_value=completed),
    ):
        exit_code = cli.main(
            [
                "--require-package",
                "nonexistent_dependency_xyz",
                "--path",
                str(tmp_path),
                "--no-color",
            ]
        )

    assert exit_code == 1


def test_cli_missing_tool_returns_nonzero(tmp_path: Path, monkeypatch) -> None:
    _mock_healthy_environment(tmp_path, monkeypatch)
    gb = 1024**3
    fake_usage = DiskUsage(total=200 * gb, used=50 * gb, free=150 * gb)

    with (
        patch("python_env_checker.diagnostics.shutil.disk_usage", return_value=fake_usage),
        patch("python_env_checker.diagnostics.shutil.which", return_value=None),
    ):
        exit_code = cli.main(
            [
                "--tool",
                "missing_git",
                "--require-package",
                "json",
                "--path",
                str(tmp_path),
                "--no-color",
            ]
        )

    assert exit_code == 1


def test_cli_malformed_path_returns_nonzero(tmp_path: Path, monkeypatch, capsys) -> None:
    _mock_healthy_environment(tmp_path, monkeypatch)
    gb = 1024**3
    fake_usage = DiskUsage(total=200 * gb, used=50 * gb, free=150 * gb)
    completed = subprocess.CompletedProcess(
        args=["tool", "--version"],
        returncode=0,
        stdout="tool 2.0.0\n",
        stderr="",
    )

    with (
        patch("python_env_checker.diagnostics.shutil.disk_usage", return_value=fake_usage),
        patch("python_env_checker.diagnostics.shutil.which", return_value="C:/bin/tool.exe"),
        patch("python_env_checker.diagnostics.subprocess.run", return_value=completed),
    ):
        exit_code = cli.main(
            [
                "--require-package",
                "json",
                "--path",
                "bad<config>path",
                "--no-color",
            ]
        )

    assert exit_code == 1
    captured = capsys.readouterr()
    assert "Malformed configuration path" in captured.out


def test_cli_invalid_min_python_exits() -> None:
    with pytest.raises(SystemExit) as exc_info:
        cli.main(["--min-python", "invalid"])
    assert exc_info.value.code == 2
