from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit, urlunsplit

_SENSITIVE_KEY_MARKERS = (
    "authorization",
    "cookie",
    "token",
    "secret",
    "password",
    "api_key",
    "apikey",
    "api-key",
    "credential",
)

_TRUE_VALUES = {
    "1",
    "true",
    "on",
    "yes",
    "open",
    "opened",
    "high",
    "up",
}

_FALSE_VALUES = {
    "0",
    "false",
    "off",
    "no",
    "closed",
    "low",
    "down",
}


def normalize_base_url(raw: str) -> str:
    """Normalize base URL for stable comparisons and storage."""
    value = raw.strip()
    split = urlsplit(value)
    scheme = split.scheme.lower()
    userinfo, sep, hostport = split.netloc.rpartition("@")
    netloc = userinfo + sep + hostport.lower() if sep else split.netloc.lower()
    path = split.path.rstrip("/")
    if path in ("", "/"):
        path = ""
    normalized = urlunsplit((scheme, netloc, path, "", ""))
    return normalized


def _is_sensitive_name(name: str) -> bool:
    lowered = name.lower()
    return any(marker in lowered for marker in _SENSITIVE_KEY_MARKERS)


def redact_sensitive(value: str) -> str:
    """Best-effort redaction for debug output."""
    lowered = value.lower()
    if any(marker in lowered for marker in ("token", "secret", "password", "authorization")):
        return "***redacted***"
    return value


def redact_debug_value(value: Any, *, _key: str | None = None) -> Any:
    """Recursively redact sensitive values for debug attributes."""
    if _key is not None and _is_sensitive_name(_key):
        return "***redacted***"
    if isinstance(value, dict):
        return {str(k): redact_debug_value(v, _key=str(k)) for k, v in value.items()}
    if isinstance(value, list):
        return [redact_debug_value(item) for item in value]
    if isinstance(value, tuple):
        return [redact_debug_value(item) for item in value]
    if isinstance(value, str):
        return redact_sensitive(value)
    return value


def parse_bool_like(value: Any, *, payload_on: Any = None, payload_off: Any = None) -> bool | None:
    """Parse common bool-like API/GPIO values.

    *payload_on*/*payload_off* are compared first (exact string match), then
    standard true/false tokens are checked. Returns None for unknown values.
    """
    if value is None:
        return None
    if payload_on is not None and str(value) == str(payload_on):
        return True
    if payload_off is not None and str(value) == str(payload_off):
        return False
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return bool(value)
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in _TRUE_VALUES:
            return True
        if normalized in _FALSE_VALUES:
            return False
        return None
    return bool(value)
