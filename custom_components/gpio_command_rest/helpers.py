"""Helper utilities for GPIO, Command & REST integration."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import shlex
from dataclasses import dataclass
from typing import Any

_LOGGER = logging.getLogger(__name__)

# Characters/patterns that indicate shell usage or injection attempts.
_FORBIDDEN_COMMAND_PATTERNS = [
    r"[;&|><`$]",
    r"\n",
    r"\r",
    r"\(",
    r"\)",
    r"\{",
    r"\}",
]


class UnsafeCommandError(ValueError):
    """Raised when a command is considered unsafe."""


class CommandExecutionError(RuntimeError):
    """Raised when command execution fails."""


@dataclass
class CommandResult:
    """Result of a command execution."""

    stdout: str
    stderr: str
    exit_code: int
    timed_out: bool = False


def validate_safe_command(command: str) -> list[str]:
    """Validate and split a command for safe execution.

    Only direct executable invocation is allowed (no shell).
    """
    if not command or not command.strip():
        raise UnsafeCommandError("Command is empty")

    raw = command.strip()
    for pattern in _FORBIDDEN_COMMAND_PATTERNS:
        if re.search(pattern, raw):
            raise UnsafeCommandError(
                f"Command contains forbidden shell pattern: {pattern}"
            )

    try:
        args = shlex.split(raw, posix=True)
    except ValueError as err:
        raise UnsafeCommandError(f"Invalid command syntax: {err}") from err

    if not args:
        raise UnsafeCommandError("Command is empty after parsing")

    # Disallow obvious shell binaries as the executable target.
    executable = args[0].lower()
    blocked_executables = {
        "sh", "bash", "zsh", "fish", "dash", "ksh", "csh", "tcsh",
        "cmd", "cmd.exe", "powershell", "powershell.exe", "pwsh", "pwsh.exe",
    }
    if executable in blocked_executables:
        raise UnsafeCommandError(
            f"Shell executable '{args[0]}' is not allowed; provide a direct command."
        )

    return args


async def async_run_command(command: str, timeout: int = 10) -> CommandResult:
    """Run a command safely without shell."""
    args = validate_safe_command(command)
    _LOGGER.debug("Executing safe command: %s", args)

    try:
        proc = await asyncio.create_subprocess_exec(
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
    except FileNotFoundError as err:
        raise CommandExecutionError(f"Executable not found: {args[0]}") from err
    except OSError as err:
        raise CommandExecutionError(f"Failed to execute command: {err}") from err

    timed_out = False
    try:
        stdout_bytes, stderr_bytes = await asyncio.wait_for(
            proc.communicate(), timeout=timeout
        )
    except asyncio.TimeoutError:
        timed_out = True
        proc.kill()
        stdout_bytes, stderr_bytes = await proc.communicate()

    stdout = (stdout_bytes or b"").decode("utf-8", errors="replace")
    stderr = (stderr_bytes or b"").decode("utf-8", errors="replace")
    exit_code = proc.returncode if proc.returncode is not None else -1

    return CommandResult(
        stdout=stdout,
        stderr=stderr,
        exit_code=exit_code,
        timed_out=timed_out,
    )


def parse_json_payload(text: str) -> Any:
    """Parse JSON text into Python data."""
    text = text.strip()
    if not text:
        raise ValueError("Empty response")
    return json.loads(text)


def extract_value(data: Any, path: str | None) -> Any:
    """Extract a value from parsed data using a simple dotted/bracket path.

    Supported examples:
      - "temperature"
      - "data.temperature"
      - "items[0].value"
      - "[0]"
      - "data.items[0].name"

    If path is empty/None, returns data as-is.
    """
    if path is None:
        return data
    path = path.strip()
    if not path or path == "$":
        return data

    # Strip leading $. for a mild JSONPath-like convenience.
    if path.startswith("$."):
        path = path[2:]
    elif path.startswith("$["):
        path = path[1:]

    current = data
    # Tokenize segments: foo, [0], ['key'], ["key"]
    tokens = re.findall(r"[^.[]]+|[[^]]*]", path)
    for token in tokens:
        if token.startswith("[") and token.endswith("]"):
            inner = token[1:-1].strip()
            if not inner:
                raise ValueError(f"Empty bracket in path: {path}")
            # quoted key
            if (inner.startswith('"') and inner.endswith('"')) or (
                inner.startswith("'") and inner.endswith("'")
            ):
                key = inner[1:-1]
                if isinstance(current, dict):
                    current = current[key]
                else:
                    raise ValueError(f"Cannot access key {key!r} on {type(current).__name__}")
            else:
                # try int index, fallback to string key
                try:
                    idx = int(inner)
                except ValueError:
                    key = inner
                    if isinstance(current, dict):
                        current = current[key]
                    else:
                        raise ValueError(
                            f"Cannot access key {key!r} on {type(current).__name__}"
                        )
                else:
                    if isinstance(current, (list, tuple)):
                        current = current[idx]
                    elif isinstance(current, dict):
                        current = current.get(idx, current.get(str(idx)))
                    else:
                        raise ValueError(
                            f"Cannot index {type(current).__name__} with {idx}"
                        )
        else:
            key = token.strip()
            if not key:
                continue
            if isinstance(current, dict):
                if key in current:
                    current = current[key]
                else:
                    raise KeyError(f"Key {key!r} not found in response")
            else:
                raise ValueError(f"Cannot access key {key!r} on {type(current).__name__}")
    return current


def coerce_value(value: Any, value_type: str | None) -> Any:
    """Coerce extracted value to configured type."""
    if value_type is None or value_type == "string":
        if isinstance(value, (dict, list)):
            return json.dumps(value, ensure_ascii=False)
        return str(value) if value is not None else None
    if value_type == "number":
        if value is None or value == "":
            return None
        if isinstance(value, bool):
            return int(value)
        if isinstance(value, (int, float)):
            return value
        return float(str(value).strip())
    if value_type == "boolean":
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            return value != 0
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"true", "1", "on", "yes", "ok", "open"}:
                return True
            if normalized in {"false", "0", "off", "no", "closed"}:
                return False
        return bool(value)
    if value_type == "json":
        return value
    return value


def redact_sensitive(value: str | None) -> str | None:
    """Redact sensitive-looking header/token values for diagnostics/debug."""
    if value is None:
        return None
    if len(value) <= 8:
        return "***"
    return value[:4] + "..." + value[-4:]
