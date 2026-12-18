# Python Environment Checker (`pyenv-check`)

A lightweight, cross-platform command-line diagnostic tool built in Python to automatically inspect a developer's Python environment and generate clear human-readable or structured JSON reports.

Developed as a Python Software Development Internship project at **RabTech Academy**.

---

## Features

- **Python Runtime Check**: Detects the active Python version, implementation, executable path, virtual environment status, and validates against a configurable minimum version.
- **Disk Space Check**: Inspects available disk space (GB and percentage) with configurable warning and failure thresholds.
- **Environment Variable Inspection**: Checks required system variables (`PATH`, `USERPROFILE`/`HOME`, plus custom `--env-var` variables) and optional developer variables (`VIRTUAL_ENV`, `PYTHONPATH`).
- **Developer Tools Verification**: Confirms required CLI tools (`git`, `pip`, or custom `--tool` entries) exist on `PATH` and respond cleanly to `--version`.
- **Dependency Verification**: Verifies required Python packages/modules (`--require-package`).
- **Configuration Path Validation**: Validates path syntax (detecting malformed paths) and checks whether required configuration files or directories exist (`--path`).
- **Dual Report Formats**: Outputs a clean human-readable report (`--format text`) or machine-readable JSON (`--format json`), with optional file saving (`--output`).
- **Meaningful Exit Codes**: Returns `0` when diagnostics succeed and `1` when failures occur (or on warnings in `--strict` mode).
- **Zero Third-Party Runtime Dependencies**: Uses only the Python standard library (`pytest` is only required for running unit tests).

---

## Project Structure

```text
python-environment-checker/
├── pyproject.toml
├── README.md
├── src/
│   └── python_env_checker/
│       ├── __init__.py
│       ├── __main__.py
│       ├── cli.py
│       ├── diagnostics.py
│       └── reports.py
└── tests/
    ├── test_cli.py
    ├── test_diagnostics.py
    └── test_reports.py
```

---

## Creating and Activating a Virtual Environment

Using an isolated virtual environment keeps dependencies clean and prevents conflicts with your global Python installation.

### 1. Navigate to the project folder

```powershell
cd python-environment-checker
```

### 2. Create the virtual environment

**Windows (PowerShell or Command Prompt):**

```powershell
python -m venv .venv
```

*(If `python` is not on your PATH on Windows, use `py -m venv .venv`.)*

### 3. Activate the virtual environment

- **Windows PowerShell:**

  ```powershell
  .\.venv\Scripts\Activate.ps1
  ```

  *(If PowerShell blocks `Activate.ps1` due to execution policy, run `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` once, or use Command Prompt's `activate.bat`, or invoke `.\.venv\Scripts\pyenv-check.exe` directly.)*

- **Windows Command Prompt (`cmd.exe`):**

  ```cmd
  .venv\Scripts\activate.bat
  ```

- **macOS / Linux (`bash` / `zsh`):**

  ```bash
  source .venv/bin/activate
  ```

Once activated, your terminal prompt will show `(.venv)`.

---

## Installation

With your virtual environment activated, install the package (including `pytest` for development/testing):

```powershell
pip install -e ".[dev]"
```

For runtime use only (without test dependencies):

```powershell
pip install .
```

Verify the installation:

```powershell
pyenv-check --version
```

---

## How to Run the Application

Run diagnostics using either console entry point (`pyenv-check` or `python-env-checker`) or via Python module execution (`python -m python_env_checker`):

```powershell
pyenv-check
```

### Available CLI Options

| Flag | Description | Default |
| --- | --- | --- |
| `--format {text,json}` | Output format (`text` or `json`) | `text` |
| `-o, --output PATH` | Save the report to a file | `None` |
| `--min-python MAJOR.MINOR` | Minimum required Python version | `3.9` |
| `--disk-path PATH` | Directory or drive to check free space | `.` |
| `--min-disk-gb FLOAT` | Minimum free disk space in GB before failing | `1.0` |
| `--warn-disk-gb FLOAT` | Free disk space threshold in GB for warnings | `5.0` |
| `--tool TOOL` | Developer tool to verify (repeatable) | `git`, `pip` |
| `--require-package PKG` | Required Python package to verify (repeatable) | `pip` |
| `--env-var VAR` | Additional required environment variable (repeatable) | `None` |
| `--path PATH` | Required config file or directory path (repeatable) | Current directory |
| `--strict` | Treat warnings as failures (exit code `1`) | `False` |
| `--no-color` | Disable ANSI colors in text output | `False` |
| `--version` | Show application version and exit | — |

---

## Example Commands

Run standard diagnostics with human-readable output:

```powershell
pyenv-check --path pyproject.toml --path README.md
```

Generate a JSON report and save it to `reports/env-report.json`:

```powershell
pyenv-check --format json --output reports/env-report.json --path pyproject.toml
```

Check custom tools, Python packages, and minimum Python version:

```powershell
pyenv-check --min-python 3.10 --tool git --tool pip --require-package pytest --env-var USERPROFILE
```

Run in strict mode (fail on warnings as well as errors):

```powershell
pyenv-check --strict
```

---

## Example Output

### Human-Readable Report (`--format text`)

```text
Python Environment Diagnostic Report
====================================
Timestamp : 2026-12-17T09:30:33+00:00
Hostname  : Tanvi
OS        : Windows-11-10.0.26200-SP0
Python    : C:\...\python-environment-checker\.venv\Scripts\python.exe

--- Runtime ---
  [PASS] Python Version: Python 3.15.0 detected (inside virtual environment).
      - version: 3.15.0
      - implementation: CPython
      - executable: C:\...\python-environment-checker\.venv\Scripts\python.exe
      - virtual_env_active: True
      - minimum_required: 3.9

--- System Resources ---
  [PASS] Disk Space: Sufficient disk space available: 148.15 GB free (63.0%).
      - target_path: C:\...\python-environment-checker
      - total_gb: 235.19
      - used_gb: 87.03
      - free_gb: 148.15
      - free_percent: 63.0
      - min_free_gb: 1.0

--- Environment Variables ---
  [PASS] Env: PATH: Environment variable 'PATH' is set (15 entries).
  [PASS] Env: USERPROFILE: Environment variable 'USERPROFILE' is set.
  [WARN] Env: VIRTUAL_ENV: Optional environment variable 'VIRTUAL_ENV' is not set.
  [PASS] Env: PYTHONPATH: Environment variable 'PYTHONPATH' is set.

--- Developer Tools ---
  [PASS] Tool: git: git version 2.56.0.windows.2
  [PASS] Tool: pip: pip 26.2.1

--- Dependencies ---
  [PASS] Dependency: pip: Package 'pip' is installed (version 26.2.1).

--- Configuration Paths ---
  [PASS] Path: pyproject.toml: Configuration path exists (file): 'pyproject.toml'.

Summary
-------
Total: 10 | Passed: 9 | Warnings: 1 | Failed: 0
Overall Status: [WARN] (exit code: 0)
Result: Diagnostics completed with warnings, but no critical errors were found.
```

### JSON Report (`--format json`)

```json
{
  "timestamp": "2026-12-17T09:30:35+00:00",
  "system": {
    "hostname": "Tanvi",
    "os": "Windows-11-10.0.26200-SP0",
    "python_executable": "C:\\...\\python-environment-checker\\.venv\\Scripts\\python.exe"
  },
  "overall_status": "WARN",
  "strict_mode": false,
  "exit_code": 0,
  "summary": {
    "total": 10,
    "passed": 9,
    "warnings": 1,
    "failed": 0
  },
  "checks": [
    {
      "name": "Python Version",
      "category": "Runtime",
      "status": "PASS",
      "message": "Python 3.15.0 detected (inside virtual environment).",
      "details": {
        "version": "3.15.0",
        "implementation": "CPython",
        "executable": "C:\\...\\python-environment-checker\\.venv\\Scripts\\python.exe",
        "virtual_env_active": true,
        "minimum_required": "3.9"
      }
    }
  ]
}
```

---

## Exit Codes

| Exit Code | Meaning |
| --- | --- |
| `0` | Diagnostic succeeded (all checks passed, or warnings only without `--strict`). |
| `1` | One or more diagnostic checks failed (or warnings occurred with `--strict`), or saving `--output` failed. |
| `2` | Invalid command-line arguments. |

---

## Running Unit Tests

Make sure the virtual environment is activated and dev dependencies are installed, then run:

```powershell
pytest
```

All tests are located in the `tests/` directory (`test_diagnostics.py`, `test_reports.py`, `test_cli.py`).
