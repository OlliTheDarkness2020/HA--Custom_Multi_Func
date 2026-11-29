"""Data update coordinator for GPIO, Command & REST integration."""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

from aiohttp import ClientError, ClientTimeout

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    AUTH_API_KEY,
    AUTH_BASIC,
    AUTH_BEARER,
    CONF_API_KEY_HEADER,
    CONF_API_KEY_VALUE,
    CONF_AUTH_TYPE,
    CONF_BEARER_TOKEN,
    CONF_BODY,
    CONF_COMMAND,
    CONF_COMMAND_STATE,
    CONF_DEBUG_MODE,
    CONF_ENTITY_ID_KEY,
    CONF_GPIO_PIN,
    CONF_ENTITY_PLATFORM,
    CONF_HEADERS,
    CONF_METHOD,
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL,
    CONF_STATE_BODY,
    CONF_STATE_HEADERS,
    CONF_STATE_METHOD,
    CONF_STATE_URL,
    CONF_TIMEOUT,
    CONF_URL,
    CONF_USERNAME,
    CONF_VALUE_TEMPLATE,
    CONF_VALUE_TYPE,
    CONF_VERIFY_SSL,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_TIMEOUT,
    DOMAIN,
    PLATFORM_BINARY_SENSOR,
    PLATFORM_BUTTON,
    PLATFORM_COVER,
    PLATFORM_SENSOR,
    PLATFORM_SWITCH,
)
from .helpers import (
    CommandExecutionError,
    CommandResult,
    UnsafeCommandError,
    async_run_command,
    coerce_value,
    extract_value,
    parse_json_payload,
)

_LOGGER = logging.getLogger(__name__)


@dataclass
class EntityResult:
    """Result of an entity update/read."""

    value: Any = None
    raw: Any = None
    ok: bool = False
    error: str | None = None
    status_code: int | None = None
    headers: dict[str, str] | None = None
    stdout: str | None = None
    stderr: str | None = None
    exit_code: int | None = None
    timestamp: float | None = None
    extra: dict[str, Any] = field(default_factory=dict)


def parse_headers(headers: Any) -> dict[str, str]:
    """Parse headers from dict, JSON string, or 'Key: Value' lines."""
    if headers is None:
        return {}
    if isinstance(headers, dict):
        return {str(k): str(v) for k, v in headers.items()}
    if isinstance(headers, str):
        text = headers.strip()
        if not text:
            return {}
        # Try JSON first
        try:
            parsed = json.loads(text)
            if isinstance(parsed, dict):
                return {str(k): str(v) for k, v in parsed.items()}
        except Exception:  # noqa: BLE001
            pass
        result: dict[str, str] = {}
        for line in text.splitlines():
            line = line.strip()
            if not line or ":" not in line:
                continue
            key, value = line.split(":", 1)
            result[key.strip()] = value.strip()
        return result
    return {}


def build_auth_headers(entry_data: dict[str, Any]) -> dict[str, str]:
    """Build auth headers from entry config."""
    auth_type = entry_data.get(CONF_AUTH_TYPE, "none")
    headers: dict[str, str] = {}
    if auth_type == AUTH_BEARER:
        token = entry_data.get(CONF_BEARER_TOKEN)
        if token:
            headers["Authorization"] = f"Bearer {token}"
    elif auth_type == AUTH_API_KEY:
        header_name = entry_data.get(CONF_API_KEY_HEADER)
        header_value = entry_data.get(CONF_API_KEY_VALUE)
        if header_name and header_value:
            headers[str(header_name)] = str(header_value)
    return headers


def build_basic_auth(entry_data: dict[str, Any]):
    """Build aiohttp basic auth if configured."""
    auth_type = entry_data.get(CONF_AUTH_TYPE, "none")
    if auth_type != AUTH_BASIC:
        return None
    username = entry_data.get(CONF_USERNAME)
    password = entry_data.get(CONF_PASSWORD)
    if username is None:
        return None
    from aiohttp import BasicAuth  # pylint: disable=import-outside-toplevel

    return BasicAuth(str(username), str(password or ""))


class GCRCoordinator(DataUpdateCoordinator[dict[str, EntityResult]]):
    """Coordinator for polling command/rest/gpio entities."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        entry_data: dict[str, Any],
        entities: list[dict[str, Any]],
        config_entry: ConfigEntry | None = None,
    ) -> None:
        scan_interval = int(entry_data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))
        init_kwargs: dict[str, Any] = {
            "name": f"{DOMAIN}_{entry_id}",
            "update_interval": timedelta(seconds=max(scan_interval, 5)),
        }
        if config_entry is not None:
            init_kwargs["config_entry"] = config_entry
        super().__init__(hass, _LOGGER, **init_kwargs)
        self.entry_id = entry_id
        self.entry_data = entry_data
        self.entities = entities
        self.gpio_backend: Any = None

    @property
    def debug_mode(self) -> bool:
        return bool(self.entry_data.get(CONF_DEBUG_MODE, False))

    @property
    def timeout(self) -> int:
        return int(self.entry_data.get(CONF_TIMEOUT, DEFAULT_TIMEOUT))

    def get_entity_config(self, uid: str) -> dict[str, Any] | None:
        for ent in self.entities:
            if ent.get(CONF_ENTITY_ID_KEY) == uid:
                return ent
        return None

    async def _async_update_data(self) -> dict[str, EntityResult]:
        results: dict[str, EntityResult] = {}
        for ent in self.entities:
            uid = ent.get(CONF_ENTITY_ID_KEY)
            if not uid:
                continue
            try:
                results[uid] = await self._async_update_entity(ent)
            except Exception as err:  # noqa: BLE001
                _LOGGER.debug("Error updating entity %s: %s", uid, err, exc_info=True)
                results[uid] = EntityResult(ok=False, error=str(err))
        return results

    async def _async_update_entity(self, ent: dict[str, Any]) -> EntityResult:
        platform = ent.get(CONF_ENTITY_PLATFORM)
        entry_type = self.entry_data.get("entry_type")

        # Buttons are action-only by default; no polling unless they have a state source.
        if platform == PLATFORM_BUTTON and not self._entity_has_state_source(ent):
            return EntityResult(ok=True, value=None, raw=None)

        if entry_type == "command":
            return await self._update_command_entity(ent)
        if entry_type == "rest":
            return await self._update_rest_entity(ent)
        if entry_type == "gpio":
            return await self._update_gpio_entity(ent)

        return EntityResult(ok=False, error=f"Unknown entry type: {entry_type}")

    def _entity_has_state_source(self, ent: dict[str, Any]) -> bool:
        if self.entry_data.get("entry_type") == "command":
            return bool(ent.get(CONF_COMMAND_STATE) or ent.get(CONF_COMMAND))
        if self.entry_data.get("entry_type") == "rest":
            return bool(ent.get(CONF_STATE_URL) or ent.get(CONF_URL))
        if self.entry_data.get("entry_type") == "gpio":
            return True
        return False

    async def _update_command_entity(self, ent: dict[str, Any]) -> EntityResult:
        command = ent.get(CONF_COMMAND_STATE) or ent.get(CONF_COMMAND)
        if not command:
            # Write-only entities (e.g. command switch with on/off only) have no state.
            return EntityResult(ok=True, value=None, raw=None)

        try:
            result = await async_run_command(str(command), timeout=self.timeout)
        except (UnsafeCommandError, CommandExecutionError) as err:
            return EntityResult(ok=False, error=str(err))
        except Exception as err:  # noqa: BLE001
            return EntityResult(ok=False, error=str(err))

        raw = result.stdout
        parsed: Any = raw
        value: Any = raw.strip()
        error: str | None = None
        if result.timed_out:
            error = f"Command timed out after {self.timeout}s"
        elif result.exit_code != 0:
            error = f"Command exited with code {result.exit_code}"

        # Try JSON parsing; fall back to plain text.
        value_template = ent.get(CONF_VALUE_TEMPLATE)
        value_type = ent.get(CONF_VALUE_TYPE)
        try:
            if raw.strip():
                try:
                    parsed = parse_json_payload(raw)
                except Exception:  # noqa: BLE001
                    parsed = raw.strip()
                extracted = extract_value(parsed, value_template)
                value = coerce_value(extracted, value_type)
            else:
                parsed = ""
                value = None
        except Exception as err:  # noqa: BLE001
            if error is None:
                error = f"Parse error: {err}"

        ok = error is None
        return EntityResult(
            value=value,
            raw=parsed,
            ok=ok,
            error=error,
            stdout=result.stdout,
            stderr=result.stderr,
            exit_code=result.exit_code,
        )

    async def _update_rest_entity(self, ent: dict[str, Any]) -> EntityResult:
        url = ent.get(CONF_STATE_URL) or ent.get(CONF_URL)
        if not url:
            return EntityResult(ok=True, value=None, raw=None)

        method = str(ent.get(CONF_STATE_METHOD) or ent.get(CONF_METHOD) or "GET").upper()
        body = ent.get(CONF_STATE_BODY) if ent.get(CONF_STATE_URL) else ent.get(CONF_BODY)
        headers = {}
        headers.update(build_auth_headers(self.entry_data))
        headers.update(parse_headers(self.entry_data.get(CONF_HEADERS)))
        if ent.get(CONF_STATE_URL):
            headers.update(parse_headers(ent.get(CONF_STATE_HEADERS)))
        else:
            headers.update(parse_headers(ent.get(CONF_HEADERS)))

        verify_ssl = bool(self.entry_data.get(CONF_VERIFY_SSL, True))
        session = async_get_clientsession(self.hass, verify_ssl=verify_ssl)
        timeout = ClientTimeout(total=self.timeout)
        auth = build_basic_auth(self.entry_data)

        request_kwargs: dict[str, Any] = {
            "method": method,
            "url": str(url),
            "headers": headers or None,
            "timeout": timeout,
        }
        if auth is not None:
            request_kwargs["auth"] = auth
        if body is not None and str(body) != "":
            body_str = str(body)
            # If body looks like JSON, send as json unless user provided content-type.
            content_type = None
            for k in headers:
                if k.lower() == "content-type":
                    content_type = headers[k]
                    break
            if content_type and "json" in content_type.lower():
                try:
                    request_kwargs["json"] = json.loads(body_str)
                except Exception:  # noqa: BLE001
                    request_kwargs["data"] = body_str
            else:
                try:
                    request_kwargs["json"] = json.loads(body_str)
                except Exception:  # noqa: BLE001
                    request_kwargs["data"] = body_str

        try:
            async with session.request(**request_kwargs) as resp:
                resp_text = await resp.text()
                status = resp.status
                resp_headers = {k: v for k, v in resp.headers.items()}
        except asyncio.TimeoutError:
            return EntityResult(ok=False, error=f"Request timed out after {self.timeout}s")
        except ClientError as err:
            return EntityResult(ok=False, error=str(err) or type(err).__name__)
        except Exception as err:  # noqa: BLE001
            return EntityResult(ok=False, error=str(err) or type(err).__name__)

        raw: Any = resp_text
        value: Any = resp_text.strip()
        error: str | None = None
        if status >= 400:
            error = f"HTTP {status}"

        value_template = ent.get(CONF_VALUE_TEMPLATE)
        value_type = ent.get(CONF_VALUE_TYPE)
        try:
            if resp_text.strip():
                try:
                    parsed = parse_json_payload(resp_text)
                except Exception:  # noqa: BLE001
                    parsed = resp_text.strip()
                raw = parsed
                extracted = extract_value(parsed, value_template)
                value = coerce_value(extracted, value_type)
            else:
                raw = ""
                value = None
        except Exception as err:  # noqa: BLE001
            if error is None:
                error = f"Parse error: {err}"

        return EntityResult(
            value=value,
            raw=raw,
            ok=error is None,
            error=error,
            status_code=status,
            headers=resp_headers,
        )

    async def _update_gpio_entity(self, ent: dict[str, Any]) -> EntityResult:
        if self.gpio_backend is None:
            return EntityResult(ok=False, error="GPIO backend not initialized")

        platform = ent.get(CONF_ENTITY_PLATFORM)
        try:
            if platform == PLATFORM_COVER:
                # Cover state is unknown unless a state source is defined; GPIO covers
                # are typically write-only relays. We report raw pin config state.
                return EntityResult(ok=True, value=None, raw={"type": "gpio_cover"})
            pin = ent.get(CONF_GPIO_PIN)
            if pin is None:
                return EntityResult(ok=False, error="No gpio_pin configured")
            value = await self.gpio_backend.async_read(int(pin))
            return EntityResult(ok=True, value=value, raw=value)
        except Exception as err:  # noqa: BLE001
            return EntityResult(ok=False, error=str(err))

    # ---- Actions ----

    async def async_execute_entity_action(
        self, ent: dict[str, Any], action: str, value: Any | None = None
    ) -> EntityResult:
        """Execute an action for an entity (switch/button/cover)."""
        if self.debug_mode:
            return EntityResult(
                ok=False,
                error="Debug mode is enabled: actions are blocked.",
                raw={"action": action, "blocked": True},
            )

        entry_type = self.entry_data.get("entry_type")
        if entry_type == "command":
            return await self._action_command(ent, action, value)
        if entry_type == "rest":
            return await self._action_rest(ent, action, value)
        if entry_type == "gpio":
            return await self._action_gpio(ent, action, value)
        return EntityResult(ok=False, error=f"Unknown entry type: {entry_type}")

    async def _action_command(self, ent: dict[str, Any], action: str, value: Any | None) -> EntityResult:
        from .const import (  # pylint: disable=import-outside-toplevel
            CONF_COMMAND_CLOSE,
            CONF_COMMAND_OFF,
            CONF_COMMAND_ON,
            CONF_COMMAND_OPEN,
            CONF_COMMAND_PAYLOAD,
            CONF_COMMAND_STOP,
        )

        action_map = {
            "turn_on": CONF_COMMAND_ON,
            "turn_off": CONF_COMMAND_OFF,
            "press": CONF_COMMAND_PAYLOAD,
            "open": CONF_COMMAND_OPEN,
            "close": CONF_COMMAND_CLOSE,
            "stop": CONF_COMMAND_STOP,
        }
        key = action_map.get(action)
        command = ent.get(key) if key else None
        if not command:
            # Fallbacks
            if action == "press":
                command = ent.get(CONF_COMMAND_ON) or ent.get(CONF_COMMAND_PAYLOAD)
            if not command:
                return EntityResult(ok=False, error=f"No command configured for action '{action}'")

        command_str = str(command)
        # Simple placeholder replacement
        if value is not None:
            command_str = command_str.replace("{{ value }}", str(value)).replace("{{value}}", str(value))

        try:
            result = await async_run_command(command_str, timeout=self.timeout)
        except (UnsafeCommandError, CommandExecutionError) as err:
            return EntityResult(ok=False, error=str(err))

        error = None
        if result.timed_out:
            error = f"Command timed out after {self.timeout}s"
        elif result.exit_code != 0:
            error = f"Command exited with code {result.exit_code}: {result.stderr.strip() or result.stdout.strip()}"
        return EntityResult(
            ok=error is None,
            error=error,
            raw=result.stdout.strip(),
            stdout=result.stdout,
            stderr=result.stderr,
            exit_code=result.exit_code,
        )

    async def _action_rest(self, ent: dict[str, Any], action: str, value: Any | None) -> EntityResult:
        from .const import (  # pylint: disable=import-outside-toplevel
            CONF_CLOSE_BODY, CONF_CLOSE_METHOD, CONF_CLOSE_URL,
            CONF_COMMAND_BODY, CONF_COMMAND_HEADERS, CONF_COMMAND_METHOD, CONF_COMMAND_URL,
            CONF_OFF_BODY, CONF_OFF_METHOD, CONF_OFF_URL,
            CONF_ON_BODY, CONF_ON_METHOD, CONF_ON_URL,
            CONF_OPEN_BODY, CONF_OPEN_METHOD, CONF_OPEN_URL,
            CONF_STOP_BODY, CONF_STOP_METHOD, CONF_STOP_URL,
        )

        action_cfg = {
            "turn_on": (CONF_ON_URL, CONF_ON_METHOD, CONF_ON_BODY),
            "turn_off": (CONF_OFF_URL, CONF_OFF_METHOD, CONF_OFF_BODY),
            "press": (CONF_COMMAND_URL, CONF_COMMAND_METHOD, CONF_COMMAND_BODY),
            "open": (CONF_OPEN_URL, CONF_OPEN_METHOD, CONF_OPEN_BODY),
            "close": (CONF_CLOSE_URL, CONF_CLOSE_METHOD, CONF_CLOSE_BODY),
            "stop": (CONF_STOP_URL, CONF_STOP_METHOD, CONF_STOP_BODY),
        }
        keys = action_cfg.get(action)
        if not keys:
            return EntityResult(ok=False, error=f"Unknown action '{action}'")

        url_key, method_key, body_key = keys
        url = ent.get(url_key) or ent.get(CONF_COMMAND_URL) or ent.get(CONF_URL)
        if not url:
            return EntityResult(ok=False, error=f"No URL configured for action '{action}'")

        method = str(ent.get(method_key) or ent.get(CONF_COMMAND_METHOD) or "POST").upper()
        body = ent.get(body_key)
        if body is None and action == "press":
            body = ent.get(CONF_COMMAND_BODY)

        headers = {}
        headers.update(build_auth_headers(self.entry_data))
        headers.update(parse_headers(self.entry_data.get(CONF_HEADERS)))
        headers.update(parse_headers(ent.get(CONF_COMMAND_HEADERS)))
        headers.update(parse_headers(ent.get(CONF_HEADERS)))

        body_str = None
        if body is not None and str(body) != "":
            body_str = str(body)
            if value is not None:
                body_str = body_str.replace("{{ value }}", str(value)).replace("{{value}}", str(value))

        verify_ssl = bool(self.entry_data.get(CONF_VERIFY_SSL, True))
        session = async_get_clientsession(self.hass, verify_ssl=verify_ssl)
        timeout = ClientTimeout(total=self.timeout)
        auth = build_basic_auth(self.entry_data)

        request_kwargs: dict[str, Any] = {
            "method": method,
            "url": str(url),
            "headers": headers or None,
            "timeout": timeout,
        }
        if auth is not None:
            request_kwargs["auth"] = auth
        if body_str is not None:
            content_type = next((headers[k] for k in headers if k.lower() == "content-type"), "")
            if "json" in content_type.lower():
                try:
                    request_kwargs["json"] = json.loads(body_str)
                except Exception:  # noqa: BLE001
                    request_kwargs["data"] = body_str
            else:
                try:
                    request_kwargs["json"] = json.loads(body_str)
                except Exception:  # noqa: BLE001
                    request_kwargs["data"] = body_str

        try:
            async with session.request(**request_kwargs) as resp:
                resp_text = await resp.text()
                status = resp.status
                resp_headers = {k: v for k, v in resp.headers.items()}
        except asyncio.TimeoutError:
            return EntityResult(ok=False, error=f"Request timed out after {self.timeout}s")
        except ClientError as err:
            return EntityResult(ok=False, error=str(err) or type(err).__name__)
        except Exception as err:  # noqa: BLE001
            return EntityResult(ok=False, error=str(err) or type(err).__name__)

        error = None if status < 400 else f"HTTP {status}"
        raw: Any = resp_text
        try:
            raw = parse_json_payload(resp_text) if resp_text.strip() else resp_text
        except Exception:  # noqa: BLE001
            raw = resp_text
        return EntityResult(
            ok=error is None,
            error=error,
            raw=raw,
            status_code=status,
            headers=resp_headers,
        )

    async def _action_gpio(self, ent: dict[str, Any], action: str, value: Any | None) -> EntityResult:
        from .const import (  # pylint: disable=import-outside-toplevel
            CONF_GPIO_COVER_CLOSE_PIN,
            CONF_GPIO_COVER_OPEN_PIN,
            CONF_GPIO_COVER_PULSE_MS,
            CONF_GPIO_COVER_STOP_PIN,
            CONF_GPIO_PIN,
            CONF_GPIO_PULSE_MS,
            PLATFORM_COVER,
        )

        if self.gpio_backend is None:
            return EntityResult(ok=False, error="GPIO backend not initialized")

        platform = ent.get(CONF_ENTITY_PLATFORM)
        try:
            if platform == PLATFORM_COVER:
                pulse_ms = int(ent.get(CONF_GPIO_COVER_PULSE_MS, 500))
                pin_map = {
                    "open": ent.get(CONF_GPIO_COVER_OPEN_PIN),
                    "close": ent.get(CONF_GPIO_COVER_CLOSE_PIN),
                    "stop": ent.get(CONF_GPIO_COVER_STOP_PIN),
                }
                pin = pin_map.get(action)
                if pin is None or pin == "":
                    return EntityResult(ok=False, error=f"No GPIO pin configured for cover action '{action}'")
                await self.gpio_backend.async_pulse(int(pin), True, pulse_ms)
                return EntityResult(ok=True, value=action, raw={"action": action, "pin": pin})

            pin = ent.get(CONF_GPIO_PIN)
            if pin is None or pin == "":
                return EntityResult(ok=False, error="No gpio_pin configured")
            pin_i = int(pin)
            pulse_ms = ent.get(CONF_GPIO_PULSE_MS)
            if action == "turn_on":
                if pulse_ms:
                    await self.gpio_backend.async_pulse(pin_i, True, int(pulse_ms))
                else:
                    await self.gpio_backend.async_write(pin_i, True)
                return EntityResult(ok=True, value=True, raw=True)
            if action == "turn_off":
                if pulse_ms:
                    await self.gpio_backend.async_pulse(pin_i, False, int(pulse_ms))
                else:
                    await self.gpio_backend.async_write(pin_i, False)
                return EntityResult(ok=True, value=False, raw=False)
            if action == "press":
                pms = int(pulse_ms or 200)
                await self.gpio_backend.async_pulse(pin_i, True, pms)
                return EntityResult(ok=True, value="pressed", raw={"pulse_ms": pms})
            return EntityResult(ok=False, error=f"Unknown GPIO action '{action}'")
        except Exception as err:  # noqa: BLE001
            return EntityResult(ok=False, error=str(err))

