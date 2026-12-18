"""System diagnostic checks for Python Environment Checker."""

from __future__ import annotations

import importlib.metadata
import importlib.util
import os
import platform
import shutil
import socket
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

from python_env_checker.reports import CheckStatus, DiagnosticCheck, DiagnosticReport

# Characters that are invalid inside Windows file/directory paths.
_INVALID_WINDOWS_PATH_CHARS = set('<>"|?*')


def check_python_version(min_version: tuple[int, int] = (3, 9)) -> DiagnosticCheck:
    """Inspect the active Python interpreter version and virtual environment state."""
    current = (sys.version_info.major, sys.version_info.minor)
    version_str = platform.python_version()
    in_venv = sys.prefix != getattr(sys, "base_prefix", sys.prefix)

    details = {
        "version": version_str,
        "implementation": platform.python_implementation(),
        "executable": sys.executable,
        "virtual_env_active": in_venv,
        "minimum_required": f"{min_version[0]}.{min_version[1]}",
    }

    if current < min_version:
        return DiagnosticCheck(
            name="Python Version",
            category="Runtime",
            status=CheckStatus.FAIL,
            message=(
                f"Python {version_str} is below the minimum required version "
                f"{min_version[0]}.{min_version[1]}."
            ),
            details=details,
        )

    venv_note = "inside virtual environment" if in_venv else "global interpreter"
    return DiagnosticCheck(
        name="Python Version",
        category="Runtime",
        status=CheckStatus.PASS,
        message=f"Python {version_str} detected ({venv_note}).",
        details=details,
    )


def check_disk_space(
    target_path: str | Path = ".",
    min_free_gb: float = 1.0,
    warn_free_gb: float = 5.0,
) -> DiagnosticCheck:
    """Inspect available disk space on the filesystem containing target_path."""
    if min_free_gb < 0 or warn_free_gb < 0:
        return DiagnosticCheck(
            name="Disk Space",
            category="System Resources",
            status=CheckStatus.FAIL,
            message="Disk space thresholds must be non-negative numbers.",
            details={"min_free_gb": min_free_gb, "warn_free_gb": warn_free_gb},
        )

    is_valid, reason = validate_config_path(str(target_path))
    if not is_valid:
        return DiagnosticCheck(
            name="Disk Space",
            category="System Resources",
            status=CheckStatus.FAIL,
            message=f"Invalid disk target path '{target_path}': {reason}",
            details={"target_path": str(target_path)},
        )

    try:
        resolved = Path(target_path).expanduser().resolve()
        usage = shutil.disk_usage(resolved)
    except (OSError, ValueError) as exc:
        return DiagnosticCheck(
            name="Disk Space",
            category="System Resources",
            status=CheckStatus.FAIL,
            message=f"Unable to inspect disk space for '{target_path}': {exc}",
            details={"target_path": str(target_path)},
        )

    bytes_per_gb = 1024**3
    total_gb = round(usage.total / bytes_per_gb, 2)
    used_gb = round(usage.used / bytes_per_gb, 2)
    free_gb = round(usage.free / bytes_per_gb, 2)
    free_percent = round((usage.free / usage.total) * 100, 1) if usage.total > 0 else 0.0

    details = {
        "target_path": str(resolved),
        "total_gb": total_gb,
        "used_gb": used_gb,
        "free_gb": free_gb,
        "free_percent": free_percent,
        "min_free_gb": min_free_gb,
    }

    if free_gb < min_free_gb:
        return DiagnosticCheck(
            name="Disk Space",
            category="System Resources",
            status=CheckStatus.FAIL,
            message=(
                f"Critically low disk space: {free_gb} GB free "
                f"(minimum required: {min_free_gb} GB)."
            ),
            details=details,
        )

    if free_gb < warn_free_gb:
        return DiagnosticCheck(
            name="Disk Space",
            category="System Resources",
            status=CheckStatus.WARN,
            message=(
                f"Low disk space warning: {free_gb} GB free "
                f"(recommended: >= {warn_free_gb} GB)."
            ),
            details=details,
        )

    return DiagnosticCheck(
        name="Disk Space",
        category="System Resources",
        status=CheckStatus.PASS,
        message=f"Sufficient disk space available: {free_gb} GB free ({free_percent}%).",
        details=details,
    )


def check_environment_variables(
    required_vars: Sequence[str] | None = None,
    optional_vars: Sequence[str] | None = None,
) -> list[DiagnosticCheck]:
    """Inspect required and optional environment variables."""
    if required_vars is None:
        home_var = "USERPROFILE" if os.name == "nt" else "HOME"
        required_vars = ["PATH", home_var]

    if optional_vars is None:
        optional_vars = ["VIRTUAL_ENV", "PYTHONPATH"]

    checks: list[DiagnosticCheck] = []

    for var_name in required_vars:
        value = os.environ.get(var_name)
        if value is None or not value.strip():
            checks.append(
                DiagnosticCheck(
                    name=f"Env: {var_name}",
                    category="Environment Variables",
                    status=CheckStatus.FAIL,
                    message=f"Required environment variable '{var_name}' is not set or empty.",
                    details={"variable": var_name, "is_set": False},
                )
            )
            continue

        details: dict[str, object] = {"variable": var_name, "is_set": True}
        if var_name.upper() == "PATH":
            entries = [entry for entry in value.split(os.pathsep) if entry.strip()]
            details["entry_count"] = len(entries)
            message = f"Environment variable 'PATH' is set ({len(entries)} entries)."
        else:
            details["value"] = value
            message = f"Environment variable '{var_name}' is set."

        checks.append(
            DiagnosticCheck(
                name=f"Env: {var_name}",
                category="Environment Variables",
                status=CheckStatus.PASS,
                message=message,
                details=details,
            )
        )

    for var_name in optional_vars:
        value = os.environ.get(var_name)
        if value is None or not value.strip():
            checks.append(
                DiagnosticCheck(
                    name=f"Env: {var_name}",
                    category="Environment Variables",
                    status=CheckStatus.WARN,
                    message=f"Optional environment variable '{var_name}' is not set.",
                    details={"variable": var_name, "is_set": False},
                )
            )
        else:
            checks.append(
                DiagnosticCheck(
                    name=f"Env: {var_name}",
                    category="Environment Variables",
                    status=CheckStatus.PASS,
                    message=f"Environment variable '{var_name}' is set.",
                    details={"variable": var_name, "is_set": True, "value": value},
                )
            )

    return checks


def check_developer_tools(
    tools: Sequence[str] = ("git", "pip"),
    timeout: float = 5.0,
) -> list[DiagnosticCheck]:
    """Verify that developer CLI tools exist on PATH and respond to --version."""
    checks: list[DiagnosticCheck] = []

    for tool in tools:
        tool_name = tool.strip()
        if not tool_name:
            checks.append(
                DiagnosticCheck(
                    name="Tool: <empty>",
                    category="Developer Tools",
                    status=CheckStatus.FAIL,
                    message="Tool name cannot be empty.",
                    details={"tool": tool},
                )
            )
            continue

        executable = shutil.which(tool_name)
        if executable is None:
            checks.append(
                DiagnosticCheck(
                    name=f"Tool: {tool_name}",
                    category="Developer Tools",
                    status=CheckStatus.FAIL,
                    message=f"Developer tool '{tool_name}' was not found on PATH.",
                    details={"tool": tool_name, "found": False},
                )
            )
            continue

        try:
            result = subprocess.run(
                [executable, "--version"],
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            checks.append(
                DiagnosticCheck(
                    name=f"Tool: {tool_name}",
                    category="Developer Tools",
                    status=CheckStatus.FAIL,
                    message=f"Failed to execute '{tool_name}': {exc}",
                    details={"tool": tool_name, "executable": executable},
                )
            )
            continue

        raw_output = (result.stdout or result.stderr or "").strip()
        first_line = raw_output.splitlines()[0] if raw_output else ""

        if result.returncode != 0:
            checks.append(
                DiagnosticCheck(
                    name=f"Tool: {tool_name}",
                    category="Developer Tools",
                    status=CheckStatus.FAIL,
                    message=(
                        f"Tool '{tool_name}' returned exit code {result.returncode}: "
                        f"{first_line or 'unknown error'}"
                    ),
                    details={
                        "tool": tool_name,
                        "executable": executable,
                        "returncode": result.returncode,
                    },
                )
            )
            continue

        checks.append(
            DiagnosticCheck(
                name=f"Tool: {tool_name}",
                category="Developer Tools",
                status=CheckStatus.PASS,
                message=first_line or f"Tool '{tool_name}' is available.",
                details={
                    "tool": tool_name,
                    "executable": executable,
                    "version_output": first_line,
                },
            )
        )

    return checks


def check_dependencies(
    required_packages: Sequence[str] = ("pip",),
) -> list[DiagnosticCheck]:
    """Verify that required Python packages/modules are installed."""
    checks: list[DiagnosticCheck] = []

    for package in required_packages:
        pkg_name = package.strip()
        if not pkg_name:
            checks.append(
                DiagnosticCheck(
                    name="Dependency: <empty>",
                    category="Dependencies",
                    status=CheckStatus.FAIL,
                    message="Package name cannot be empty.",
                    details={"package": package},
                )
            )
            continue

        version: str | None = None
        installed = False

        try:
            version = importlib.metadata.version(pkg_name)
            installed = True
        except importlib.metadata.PackageNotFoundError:
            # Fall back to module import spec for standard/module-named packages.
            module_name = pkg_name.replace("-", "_")
            if importlib.util.find_spec(module_name) is not None:
                installed = True

        if not installed:
            checks.append(
                DiagnosticCheck(
                    name=f"Dependency: {pkg_name}",
                    category="Dependencies",
                    status=CheckStatus.FAIL,
                    message=f"Required Python dependency '{pkg_name}' is missing.",
                    details={"package": pkg_name, "installed": False},
                )
            )
        else:
            details: dict[str, object] = {"package": pkg_name, "installed": True}
            if version is not None:
                details["version"] = version
                msg = f"Package '{pkg_name}' is installed (version {version})."
            else:
                msg = f"Module '{pkg_name}' is available."

            checks.append(
                DiagnosticCheck(
                    name=f"Dependency: {pkg_name}",
                    category="Dependencies",
                    status=CheckStatus.PASS,
                    message=msg,
                    details=details,
                )
            )

    return checks


def validate_config_path(raw_path: str) -> tuple[bool, str]:
    """Validate that a configuration path string is well-formed.

    Returns (True, "") if valid, or (False, reason) if malformed.
    """
    if not isinstance(raw_path, str) or not raw_path.strip():
        return False, "Configuration path cannot be empty or whitespace."

    if "\x00" in raw_path:
        return False, "Configuration path contains a null byte."

    # Check for illegal Windows filename characters and misplaced colons.
    for index, char in enumerate(raw_path):
        if char in _INVALID_WINDOWS_PATH_CHARS:
            return False, f"Configuration path contains illegal character '{char}'."
        if char == ":":
            is_windows_drive_colon = (
                index == 1
                and raw_path[0].isalpha()
                and (len(raw_path) == 2 or raw_path[2] in ("\\", "/"))
            )
            if not is_windows_drive_colon:
                return False, "Configuration path contains a misplaced colon ':'."

    try:
        Path(raw_path).expanduser()
    except (OSError, RuntimeError, ValueError) as exc:
        return False, f"Configuration path is malformed: {exc}"

    return True, ""


def check_config_paths(paths: Sequence[str] | None = None) -> list[DiagnosticCheck]:
    """Check whether required configuration paths are well-formed and exist."""
    if paths is None:
        paths = [str(Path.cwd())]

    checks: list[DiagnosticCheck] = []

    for raw_path in paths:
        is_valid, reason = validate_config_path(raw_path)
        if not is_valid:
            checks.append(
                DiagnosticCheck(
                    name=f"Path: {raw_path!r}",
                    category="Configuration Paths",
                    status=CheckStatus.FAIL,
                    message=f"Malformed configuration path '{raw_path}': {reason}",
                    details={"path": raw_path, "malformed": True, "exists": False},
                )
            )
            continue

        try:
            candidate = Path(raw_path).expanduser()
            exists = candidate.exists()
            if exists:
                resolved = str(candidate.resolve())
                path_type = "directory" if candidate.is_dir() else "file"
            else:
                resolved = str(candidate)
                path_type = "missing"
        except OSError as exc:
            checks.append(
                DiagnosticCheck(
                    name=f"Path: {raw_path}",
                    category="Configuration Paths",
                    status=CheckStatus.FAIL,
                    message=f"Unable to inspect path '{raw_path}': {exc}",
                    details={"path": raw_path, "malformed": False, "exists": False},
                )
            )
            continue

        if not exists:
            checks.append(
                DiagnosticCheck(
                    name=f"Path: {raw_path}",
                    category="Configuration Paths",
                    status=CheckStatus.FAIL,
                    message=f"Required configuration path does not exist: '{raw_path}'.",
                    details={
                        "path": raw_path,
                        "resolved_path": resolved,
                        "malformed": False,
                        "exists": False,
                    },
                )
            )
        else:
            checks.append(
                DiagnosticCheck(
                    name=f"Path: {raw_path}",
                    category="Configuration Paths",
                    status=CheckStatus.PASS,
                    message=f"Configuration path exists ({path_type}): '{raw_path}'.",
                    details={
                        "path": raw_path,
                        "resolved_path": resolved,
                        "type": path_type,
                        "exists": True,
                    },
                )
            )

    return checks


def run_all_diagnostics(
    *,
    min_python: tuple[int, int] = (3, 9),
    disk_path: str | Path = ".",
    min_free_gb: float = 1.0,
    warn_free_gb: float = 5.0,
    required_env_vars: Sequence[str] | None = None,
    optional_env_vars: Sequence[str] | None = None,
    tools: Sequence[str] = ("git", "pip"),
    required_packages: Sequence[str] = ("pip",),
    config_paths: Sequence[str] | None = None,
    strict: bool = False,
) -> DiagnosticReport:
    """Run all system diagnostic checks and return a DiagnosticReport."""
    checks: list[DiagnosticCheck] = []
    checks.append(check_python_version(min_version=min_python))
    checks.append(
        check_disk_space(
            target_path=disk_path,
            min_free_gb=min_free_gb,
            warn_free_gb=warn_free_gb,
        )
    )
    checks.extend(
        check_environment_variables(
            required_vars=required_env_vars,
            optional_vars=optional_env_vars,
        )
    )
    checks.extend(check_developer_tools(tools=tools))
    checks.extend(check_dependencies(required_packages=required_packages))
    checks.extend(check_config_paths(paths=config_paths))

    return DiagnosticReport(
        timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        hostname=socket.gethostname(),
        os_info=platform.platform(),
        python_executable=sys.executable,
        checks=checks,
        strict=strict,
    )
