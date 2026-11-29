"""Config flow for GPIO, Command & REST integration."""

from __future__ import annotations

import copy
import uuid
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector

from .const import (
    AUTH_API_KEY,
    AUTH_BASIC,
    AUTH_BEARER,
    AUTH_NONE,
    CONF_API_KEY_HEADER,
    CONF_API_KEY_VALUE,
    CONF_AUTH_TYPE,
    CONF_BEARER_TOKEN,
    CONF_BODY,
    CONF_CLOSE_BODY,
    CONF_CLOSE_METHOD,
    CONF_CLOSE_URL,
    CONF_COMMAND,
    CONF_COMMAND_BODY,
    CONF_COMMAND_CLOSE,
    CONF_COMMAND_HEADERS,
    CONF_COMMAND_METHOD,
    CONF_COMMAND_OFF,
    CONF_COMMAND_ON,
    CONF_COMMAND_OPEN,
    CONF_COMMAND_PAYLOAD,
    CONF_COMMAND_STATE,
    CONF_COMMAND_STOP,
    CONF_COMMAND_URL,
    CONF_DEBUG_MODE,
    CONF_DEVICE_CLASS,
    CONF_ENTITIES,
    CONF_ENTITY_ID_KEY,
    CONF_ENTITY_NAME,
    CONF_ENTITY_PLATFORM,
    CONF_ENTRY_TYPE,
    CONF_GPIO_ACTIVE_LOW,
    CONF_GPIO_BACKEND,
    CONF_GPIO_CHIP,
    CONF_GPIO_COVER_ACTIVE_LOW,
    CONF_GPIO_COVER_CLOSE_PIN,
    CONF_GPIO_COVER_OPEN_PIN,
    CONF_GPIO_COVER_PULSE_MS,
    CONF_GPIO_COVER_STOP_PIN,
    CONF_GPIO_DIRECTION,
    CONF_GPIO_INITIAL,
    CONF_GPIO_PIN,
    CONF_GPIO_PULL,
    CONF_GPIO_PULSE_MS,
    CONF_HEADERS,
    CONF_ICON,
    CONF_INVERT,
    CONF_METHOD,
    CONF_NAME,
    CONF_OFF_BODY,
    CONF_OFF_METHOD,
    CONF_OFF_URL,
    CONF_ON_BODY,
    CONF_ON_METHOD,
    CONF_ON_URL,
    CONF_OPEN_BODY,
    CONF_OPEN_METHOD,
    CONF_OPEN_URL,
    CONF_PASSWORD,
    CONF_PAYLOAD_OFF,
    CONF_PAYLOAD_ON,
    CONF_SCAN_INTERVAL,
    CONF_STATE_BODY,
    CONF_STATE_HEADERS,
    CONF_STATE_METHOD,
    CONF_STATE_URL,
    CONF_STOP_BODY,
    CONF_STOP_METHOD,
    CONF_STOP_URL,
    CONF_TIMEOUT,
    CONF_UNIT_OF_MEASUREMENT,
    CONF_URL,
    CONF_USERNAME,
    CONF_VALUE_TEMPLATE,
    CONF_VALUE_TYPE,
    CONF_VERIFY_SSL,
    DEFAULT_DEBUG_MODE,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_TIMEOUT,
    DEFAULT_VERIFY_SSL,
    DOMAIN,
    ENTRY_TYPE_COMMAND,
    ENTRY_TYPE_GPIO,
    ENTRY_TYPE_REST,
    GPIO_BACKEND_GPIOD,
    GPIO_BACKEND_REMOTE_PIGPIO,
    GPIO_DIRECTION_IN,
    GPIO_DIRECTION_OUT,
    GPIO_PULL_DOWN,
    GPIO_PULL_NONE,
    GPIO_PULL_UP,
    HTTP_METHODS,
    PLATFORM_BINARY_SENSOR,
    PLATFORM_BUTTON,
    PLATFORM_COVER,
    PLATFORM_SENSOR,
    PLATFORM_SWITCH,
    VALUE_TYPE_BOOLEAN,
    VALUE_TYPE_JSON,
    VALUE_TYPE_NUMBER,
    VALUE_TYPE_STRING,
)


def _entity_platforms_for_entry_type(entry_type: str) -> list[str]:
    if entry_type == ENTRY_TYPE_GPIO:
        return [PLATFORM_BINARY_SENSOR, PLATFORM_SWITCH, PLATFORM_COVER]
    return [PLATFORM_SENSOR, PLATFORM_BINARY_SENSOR, PLATFORM_SWITCH, PLATFORM_COVER, PLATFORM_BUTTON]


def _default_name(entry_type: str) -> str:
    return {
        ENTRY_TYPE_GPIO: "GPIO",
        ENTRY_TYPE_COMMAND: "Command",
        ENTRY_TYPE_REST: "REST",
    }.get(entry_type, "GPIO Command REST")


def _sanitize_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text if text else None


def _optional_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    return int(value)


class GCRConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow."""

    VERSION = 1

    def __init__(self) -> None:
        self._entry_type: str | None = None
        self._base_data: dict[str, Any] = {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        if user_input is not None:
            self._entry_type = user_input[CONF_ENTRY_TYPE]
            return await self.async_step_connection()

        schema = vol.Schema(
            {
                vol.Required(CONF_ENTRY_TYPE): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[
                            {"value": ENTRY_TYPE_GPIO, "label": "GPIO"},
                            {"value": ENTRY_TYPE_COMMAND, "label": "Command"},
                            {"value": ENTRY_TYPE_REST, "label": "REST"},
                        ],
                        mode=selector.SelectSelectorMode.LIST,
                    )
                )
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    async def async_step_connection(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        entry_type = self._entry_type or ENTRY_TYPE_REST
        errors: dict[str, str] = {}

        if user_input is not None:
            data = {CONF_ENTRY_TYPE: entry_type}
            data[CONF_NAME] = _sanitize_text(user_input.get(CONF_NAME)) or _default_name(entry_type)
            data[CONF_SCAN_INTERVAL] = int(user_input.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))
            data[CONF_TIMEOUT] = int(user_input.get(CONF_TIMEOUT, DEFAULT_TIMEOUT))
            data[CONF_DEBUG_MODE] = bool(user_input.get(CONF_DEBUG_MODE, DEFAULT_DEBUG_MODE))

            if entry_type == ENTRY_TYPE_GPIO:
                data[CONF_GPIO_BACKEND] = user_input.get(CONF_GPIO_BACKEND, GPIO_BACKEND_GPIOD)
                data[CONF_GPIO_CHIP] = _sanitize_text(user_input.get(CONF_GPIO_CHIP)) or "/dev/gpiochip0"
                data["gpio_host"] = _sanitize_text(user_input.get("gpio_host")) or "localhost"
                data["gpio_port"] = int(user_input.get("gpio_port", 8888))
            elif entry_type == ENTRY_TYPE_REST:
                data[CONF_URL] = _sanitize_text(user_input.get(CONF_URL))
                data[CONF_VERIFY_SSL] = bool(user_input.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL))
                data[CONF_AUTH_TYPE] = user_input.get(CONF_AUTH_TYPE, AUTH_NONE)
                data[CONF_USERNAME] = _sanitize_text(user_input.get(CONF_USERNAME))
                data[CONF_PASSWORD] = user_input.get(CONF_PASSWORD)
                data[CONF_BEARER_TOKEN] = _sanitize_text(user_input.get(CONF_BEARER_TOKEN))
                data[CONF_API_KEY_HEADER] = _sanitize_text(user_input.get(CONF_API_KEY_HEADER))
                data[CONF_API_KEY_VALUE] = _sanitize_text(user_input.get(CONF_API_KEY_VALUE))
                data[CONF_HEADERS] = _sanitize_text(user_input.get(CONF_HEADERS))
            elif entry_type == ENTRY_TYPE_COMMAND:
                # No required connection fields; commands are per-entity.
                pass

            await self.async_set_unique_id(f"{DOMAIN}_{entry_type}_{uuid.uuid4().hex[:8]}")
            self._abort_if_unique_id_configured()

            title = data[CONF_NAME]
            return self.async_create_entry(title=title, data=data, options={CONF_ENTITIES: []})

        schema = self._connection_schema(entry_type)
        return self.async_show_form(step_id="connection", data_schema=schema, errors=errors)

    def _connection_schema(self, entry_type: str) -> vol.Schema:
        base: dict[Any, Any] = {
            vol.Required(CONF_NAME, default=_default_name(entry_type)): str,
            vol.Required(CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL): selector.NumberSelector(
                selector.NumberSelectorConfig(min=5, max=86400, step=1, mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Required(CONF_TIMEOUT, default=DEFAULT_TIMEOUT): selector.NumberSelector(
                selector.NumberSelectorConfig(min=1, max=60, step=1, mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Required(CONF_DEBUG_MODE, default=DEFAULT_DEBUG_MODE): bool,
        }
        if entry_type == ENTRY_TYPE_GPIO:
            base[vol.Required(CONF_GPIO_BACKEND, default=GPIO_BACKEND_GPIOD)] = selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        {"value": GPIO_BACKEND_GPIOD, "label": "Local gpiod (/dev/gpiochip*)"},
                        {"value": GPIO_BACKEND_REMOTE_PIGPIO, "label": "Remote pigpio (optional)"},
                    ],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            )
            base[vol.Required(CONF_GPIO_CHIP, default="/dev/gpiochip0")] = str
            base[vol.Optional("gpio_host", default="localhost")] = str
            base[vol.Optional("gpio_port", default=8888)] = selector.NumberSelector(
                selector.NumberSelectorConfig(min=1, max=65535, step=1, mode=selector.NumberSelectorMode.BOX)
            )
        elif entry_type == ENTRY_TYPE_REST:
            base[vol.Optional(CONF_URL)] = str
            base[vol.Required(CONF_VERIFY_SSL, default=DEFAULT_VERIFY_SSL)] = bool
            base[vol.Required(CONF_AUTH_TYPE, default=AUTH_NONE)] = selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        {"value": AUTH_NONE, "label": "None"},
                        {"value": AUTH_BASIC, "label": "Basic Auth"},
                        {"value": AUTH_BEARER, "label": "Bearer Token"},
                        {"value": AUTH_API_KEY, "label": "API Key Header"},
                    ],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            )
            base[vol.Optional(CONF_USERNAME)] = str
            base[vol.Optional(CONF_PASSWORD)] = selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
            )
            base[vol.Optional(CONF_BEARER_TOKEN)] = selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
            )
            base[vol.Optional(CONF_API_KEY_HEADER)] = str
            base[vol.Optional(CONF_API_KEY_VALUE)] = selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
            )
            base[vol.Optional(CONF_HEADERS)] = selector.TextSelector(
                selector.TextSelectorConfig(multiline=True)
            )
        return vol.Schema(base)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry) -> config_entries.OptionsFlow:
        return GCROptionsFlow(config_entry)


def _entity_summary(ent: dict[str, Any]) -> str:
    name = ent.get(CONF_ENTITY_NAME) or ent.get(CONF_ENTITY_ID_KEY) or "entity"
    platform = ent.get(CONF_ENTITY_PLATFORM, "?")
    return f"{name} ({platform})"


def _text_default(value: Any, fallback: str = "") -> str:
    if value is None:
        return fallback
    return str(value)


class GCROptionsFlow(config_entries.OptionsFlow):
    """Options flow for managing connection and entities."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self._entry = config_entry
        self._entities: list[dict[str, Any]] = copy.deepcopy(
            list({**config_entry.data, **config_entry.options}.get(CONF_ENTITIES, []))
        )
        self._selected_entity_uid: str | None = None
        self._pending_platform: str | None = None

    def _entry_type(self) -> str:
        merged = {**self._entry.data, **self._entry.options}
        return str(merged.get(CONF_ENTRY_TYPE, ENTRY_TYPE_REST))

    def _merged(self) -> dict[str, Any]:
        return {**self._entry.data, **self._entry.options}

    def _save_options(self, extra: dict[str, Any] | None = None) -> FlowResult:
        options = {**self._entry.options}
        if extra:
            options.update(extra)
        options[CONF_ENTITIES] = self._entities
        return self.async_create_entry(title="", data=options)

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        return self.async_show_menu(
            step_id="init",
            menu_options=["edit_connection", "add_entity", "edit_entity", "remove_entity"],
        )

    async def async_step_edit_connection(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        entry_type = self._entry_type()
        merged = self._merged()
        errors: dict[str, str] = {}

        if user_input is not None:
            opts = {**self._entry.options}
            opts[CONF_NAME] = _sanitize_text(user_input.get(CONF_NAME)) or merged.get(CONF_NAME) or _default_name(entry_type)
            opts[CONF_SCAN_INTERVAL] = int(user_input.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))
            opts[CONF_TIMEOUT] = int(user_input.get(CONF_TIMEOUT, DEFAULT_TIMEOUT))
            opts[CONF_DEBUG_MODE] = bool(user_input.get(CONF_DEBUG_MODE, DEFAULT_DEBUG_MODE))

            if entry_type == ENTRY_TYPE_GPIO:
                opts[CONF_GPIO_BACKEND] = user_input.get(CONF_GPIO_BACKEND, GPIO_BACKEND_GPIOD)
                opts[CONF_GPIO_CHIP] = _sanitize_text(user_input.get(CONF_GPIO_CHIP)) or "/dev/gpiochip0"
                opts["gpio_host"] = _sanitize_text(user_input.get("gpio_host")) or "localhost"
                opts["gpio_port"] = int(user_input.get("gpio_port", 8888))
            elif entry_type == ENTRY_TYPE_REST:
                opts[CONF_URL] = _sanitize_text(user_input.get(CONF_URL))
                opts[CONF_VERIFY_SSL] = bool(user_input.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL))
                opts[CONF_AUTH_TYPE] = user_input.get(CONF_AUTH_TYPE, AUTH_NONE)
                opts[CONF_USERNAME] = _sanitize_text(user_input.get(CONF_USERNAME))
                opts[CONF_PASSWORD] = user_input.get(CONF_PASSWORD)
                opts[CONF_BEARER_TOKEN] = _sanitize_text(user_input.get(CONF_BEARER_TOKEN))
                opts[CONF_API_KEY_HEADER] = _sanitize_text(user_input.get(CONF_API_KEY_HEADER))
                opts[CONF_API_KEY_VALUE] = _sanitize_text(user_input.get(CONF_API_KEY_VALUE))
                opts[CONF_HEADERS] = _sanitize_text(user_input.get(CONF_HEADERS))

            opts[CONF_ENTITIES] = self._entities
            return self.async_create_entry(title="", data=opts)

        schema = self._connection_schema(entry_type, merged)
        return self.async_show_form(step_id="edit_connection", data_schema=schema, errors=errors)

    def _connection_schema(self, entry_type: str, merged: dict[str, Any]) -> vol.Schema:
        base: dict[Any, Any] = {
            vol.Required(CONF_NAME, default=_text_default(merged.get(CONF_NAME), _default_name(entry_type))): str,
            vol.Required(CONF_SCAN_INTERVAL, default=int(merged.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))): selector.NumberSelector(
                selector.NumberSelectorConfig(min=5, max=86400, step=1, mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Required(CONF_TIMEOUT, default=int(merged.get(CONF_TIMEOUT, DEFAULT_TIMEOUT))): selector.NumberSelector(
                selector.NumberSelectorConfig(min=1, max=60, step=1, mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Required(CONF_DEBUG_MODE, default=bool(merged.get(CONF_DEBUG_MODE, DEFAULT_DEBUG_MODE))): bool,
        }
        if entry_type == ENTRY_TYPE_GPIO:
            base[vol.Required(CONF_GPIO_BACKEND, default=merged.get(CONF_GPIO_BACKEND, GPIO_BACKEND_GPIOD))] = selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        {"value": GPIO_BACKEND_GPIOD, "label": "Local gpiod (/dev/gpiochip*)"},
                        {"value": GPIO_BACKEND_REMOTE_PIGPIO, "label": "Remote pigpio (optional)"},
                    ],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            )
            base[vol.Required(CONF_GPIO_CHIP, default=_text_default(merged.get(CONF_GPIO_CHIP), "/dev/gpiochip0"))] = str
            base[vol.Optional("gpio_host", default=_text_default(merged.get("gpio_host"), "localhost"))] = str
            base[vol.Optional("gpio_port", default=int(merged.get("gpio_port", 8888)))] = selector.NumberSelector(
                selector.NumberSelectorConfig(min=1, max=65535, step=1, mode=selector.NumberSelectorMode.BOX)
            )
        elif entry_type == ENTRY_TYPE_REST:
            base[vol.Optional(CONF_URL, default=_text_default(merged.get(CONF_URL), ""))] = str
            base[vol.Required(CONF_VERIFY_SSL, default=bool(merged.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL)))] = bool
            base[vol.Required(CONF_AUTH_TYPE, default=merged.get(CONF_AUTH_TYPE, AUTH_NONE))] = selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        {"value": AUTH_NONE, "label": "None"},
                        {"value": AUTH_BASIC, "label": "Basic Auth"},
                        {"value": AUTH_BEARER, "label": "Bearer Token"},
                        {"value": AUTH_API_KEY, "label": "API Key Header"},
                    ],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            )
            base[vol.Optional(CONF_USERNAME, default=_text_default(merged.get(CONF_USERNAME), ""))] = str
            base[vol.Optional(CONF_PASSWORD, default=_text_default(merged.get(CONF_PASSWORD), ""))] = selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
            )
            base[vol.Optional(CONF_BEARER_TOKEN, default=_text_default(merged.get(CONF_BEARER_TOKEN), ""))] = selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
            )
            base[vol.Optional(CONF_API_KEY_HEADER, default=_text_default(merged.get(CONF_API_KEY_HEADER), ""))] = str
            base[vol.Optional(CONF_API_KEY_VALUE, default=_text_default(merged.get(CONF_API_KEY_VALUE), ""))] = selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
            )
            base[vol.Optional(CONF_HEADERS, default=_text_default(merged.get(CONF_HEADERS), ""))] = selector.TextSelector(
                selector.TextSelectorConfig(multiline=True)
            )
        return vol.Schema(base)

    async def async_step_add_entity(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        entry_type = self._entry_type()
        platforms = _entity_platforms_for_entry_type(entry_type)
        if user_input is not None:
            self._pending_platform = user_input[CONF_ENTITY_PLATFORM]
            return await self.async_step_add_entity_details()

        schema = vol.Schema(
            {
                vol.Required(CONF_ENTITY_PLATFORM): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[{"value": p, "label": p} for p in platforms],
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                )
            }
        )
        return self.async_show_form(step_id="add_entity", data_schema=schema)

    async def async_step_add_entity_details(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        entry_type = self._entry_type()
        platform = self._pending_platform or PLATFORM_SENSOR
        errors: dict[str, str] = {}
        if user_input is not None:
            ent = self._entity_from_input(user_input, platform, existing=None)
            self._entities.append(ent)
            self._pending_platform = None
            return self._save_options()

        schema = self._entity_schema(entry_type, platform, existing=None)
        return self.async_show_form(
            step_id="add_entity_details",
            data_schema=schema,
            errors=errors,
            description_placeholders={"platform": platform},
        )

    async def async_step_edit_entity(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        if not self._entities:
            return self.async_abort(reason="no_entities")
        if user_input is not None:
            self._selected_entity_uid = user_input["entity_uid"]
            return await self.async_step_edit_entity_details()

        options = [
            {"value": ent.get(CONF_ENTITY_ID_KEY), "label": _entity_summary(ent)}
            for ent in self._entities
            if ent.get(CONF_ENTITY_ID_KEY)
        ]
        schema = vol.Schema(
            {
                vol.Required("entity_uid"): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=options, mode=selector.SelectSelectorMode.LIST)
                )
            }
        )
        return self.async_show_form(step_id="edit_entity", data_schema=schema)

    async def async_step_edit_entity_details(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        entry_type = self._entry_type()
        uid = self._selected_entity_uid
        existing = next((e for e in self._entities if e.get(CONF_ENTITY_ID_KEY) == uid), None)
        if existing is None:
            return self.async_abort(reason="entity_not_found")

        platform = existing.get(CONF_ENTITY_PLATFORM, PLATFORM_SENSOR)
        if user_input is not None:
            updated = self._entity_from_input(user_input, platform, existing=existing)
            for i, e in enumerate(self._entities):
                if e.get(CONF_ENTITY_ID_KEY) == uid:
                    self._entities[i] = updated
                    break
            self._selected_entity_uid = None
            return self._save_options()

        schema = self._entity_schema(entry_type, platform, existing=existing)
        return self.async_show_form(
            step_id="edit_entity_details",
            data_schema=schema,
            description_placeholders={"entity_name": existing.get(CONF_ENTITY_NAME, uid)},
        )

    async def async_step_remove_entity(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        if not self._entities:
            return self.async_abort(reason="no_entities")
        if user_input is not None:
            uid = user_input["entity_uid"]
            self._entities = [e for e in self._entities if e.get(CONF_ENTITY_ID_KEY) != uid]
            return self._save_options()

        options = [
            {"value": ent.get(CONF_ENTITY_ID_KEY), "label": _entity_summary(ent)}
            for ent in self._entities
            if ent.get(CONF_ENTITY_ID_KEY)
        ]
        schema = vol.Schema(
            {
                vol.Required("entity_uid"): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=options, mode=selector.SelectSelectorMode.LIST)
                )
            }
        )
        return self.async_show_form(step_id="remove_entity", data_schema=schema)

    def _entity_from_input(
        self, user_input: dict[str, Any], platform: str, existing: dict[str, Any] | None
    ) -> dict[str, Any]:
        ent: dict[str, Any] = copy.deepcopy(existing) if existing else {}
        ent[CONF_ENTITY_ID_KEY] = ent.get(CONF_ENTITY_ID_KEY) or uuid.uuid4().hex[:12]
        ent[CONF_ENTITY_PLATFORM] = platform
        ent[CONF_ENTITY_NAME] = _sanitize_text(user_input.get(CONF_ENTITY_NAME)) or ent.get(CONF_ENTITY_NAME) or platform

        # Common optional fields
        for key in (CONF_ICON, CONF_DEVICE_CLASS, CONF_VALUE_TEMPLATE, CONF_VALUE_TYPE, CONF_UNIT_OF_MEASUREMENT):
            if key in user_input:
                val = _sanitize_text(user_input.get(key))
                if val is None:
                    ent.pop(key, None)
                else:
                    ent[key] = val
        for key in (CONF_INVERT,):
            if key in user_input:
                ent[key] = bool(user_input.get(key))
        for key in (CONF_PAYLOAD_ON, CONF_PAYLOAD_OFF):
            if key in user_input:
                val = _sanitize_text(user_input.get(key))
                if val is None:
                    ent.pop(key, None)
                else:
                    ent[key] = val

        # Platform/entry type specific
        for key in self._entity_input_keys(self._entry_type(), platform):
            if key not in user_input:
                continue
            value = user_input.get(key)
            if isinstance(value, str):
                value = _sanitize_text(value)
            if value is None or value == "":
                ent.pop(key, None)
                continue
            # Treat optional GPIO cover stop pin 0 as "not configured".
            if key == CONF_GPIO_COVER_STOP_PIN:
                try:
                    if int(value) == 0:
                        ent.pop(key, None)
                        continue
                except Exception:  # noqa: BLE001
                    pass
            ent[key] = value
        return ent

    def _entity_input_keys(self, entry_type: str, platform: str) -> list[str]:
        keys: list[str] = []
        if entry_type == ENTRY_TYPE_GPIO:
            if platform == PLATFORM_COVER:
                keys += [
                    CONF_GPIO_COVER_OPEN_PIN, CONF_GPIO_COVER_CLOSE_PIN, CONF_GPIO_COVER_STOP_PIN,
                    CONF_GPIO_COVER_PULSE_MS, CONF_GPIO_COVER_ACTIVE_LOW,
                ]
            else:
                keys += [CONF_GPIO_PIN, CONF_GPIO_DIRECTION, CONF_GPIO_PULL, CONF_GPIO_ACTIVE_LOW, CONF_GPIO_INITIAL, CONF_GPIO_PULSE_MS]
        elif entry_type == ENTRY_TYPE_COMMAND:
            if platform in (PLATFORM_SENSOR, PLATFORM_BINARY_SENSOR):
                keys += [CONF_COMMAND, CONF_COMMAND_STATE]
            elif platform == PLATFORM_SWITCH:
                keys += [CONF_COMMAND_STATE, CONF_COMMAND_ON, CONF_COMMAND_OFF]
            elif platform == PLATFORM_BUTTON:
                keys += [CONF_COMMAND_PAYLOAD, CONF_COMMAND_ON]
            elif platform == PLATFORM_COVER:
                keys += [CONF_COMMAND_STATE, CONF_COMMAND_OPEN, CONF_COMMAND_CLOSE, CONF_COMMAND_STOP]
        elif entry_type == ENTRY_TYPE_REST:
            if platform in (PLATFORM_SENSOR, PLATFORM_BINARY_SENSOR):
                keys += [CONF_URL, CONF_METHOD, CONF_HEADERS, CONF_BODY, CONF_STATE_URL, CONF_STATE_METHOD, CONF_STATE_HEADERS, CONF_STATE_BODY]
            elif platform == PLATFORM_SWITCH:
                keys += [CONF_STATE_URL, CONF_STATE_METHOD, CONF_STATE_HEADERS, CONF_STATE_BODY, CONF_ON_URL, CONF_ON_METHOD, CONF_ON_BODY, CONF_OFF_URL, CONF_OFF_METHOD, CONF_OFF_BODY]
            elif platform == PLATFORM_BUTTON:
                keys += [CONF_COMMAND_URL, CONF_COMMAND_METHOD, CONF_COMMAND_HEADERS, CONF_COMMAND_BODY]
            elif platform == PLATFORM_COVER:
                keys += [CONF_STATE_URL, CONF_STATE_METHOD, CONF_STATE_HEADERS, CONF_STATE_BODY, CONF_OPEN_URL, CONF_OPEN_METHOD, CONF_OPEN_BODY, CONF_CLOSE_URL, CONF_CLOSE_METHOD, CONF_CLOSE_BODY, CONF_STOP_URL, CONF_STOP_METHOD, CONF_STOP_BODY]
        return keys

    def _entity_schema(self, entry_type: str, platform: str, existing: dict[str, Any] | None) -> vol.Schema:
        ex = existing or {}
        schema: dict[Any, Any] = {
            vol.Required(CONF_ENTITY_NAME, default=_text_default(ex.get(CONF_ENTITY_NAME), "")): str,
        }

        # Common
        schema[vol.Optional(CONF_ICON, default=_text_default(ex.get(CONF_ICON), ""))] = str
        schema[vol.Optional(CONF_DEVICE_CLASS, default=_text_default(ex.get(CONF_DEVICE_CLASS), ""))] = str

        if platform in (PLATFORM_SENSOR, PLATFORM_BINARY_SENSOR, PLATFORM_SWITCH, PLATFORM_COVER):
            schema[vol.Optional(CONF_VALUE_TEMPLATE, default=_text_default(ex.get(CONF_VALUE_TEMPLATE), ""))] = str
            schema[vol.Optional(CONF_VALUE_TYPE, default=_text_default(ex.get(CONF_VALUE_TYPE), VALUE_TYPE_STRING))] = selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[VALUE_TYPE_STRING, VALUE_TYPE_NUMBER, VALUE_TYPE_BOOLEAN, VALUE_TYPE_JSON],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            )
        if platform == PLATFORM_SENSOR:
            schema[vol.Optional(CONF_UNIT_OF_MEASUREMENT, default=_text_default(ex.get(CONF_UNIT_OF_MEASUREMENT), ""))] = str
        if platform in (PLATFORM_BINARY_SENSOR, PLATFORM_SWITCH, PLATFORM_COVER):
            schema[vol.Optional(CONF_INVERT, default=bool(ex.get(CONF_INVERT, False)))] = bool
            schema[vol.Optional(CONF_PAYLOAD_ON, default=_text_default(ex.get(CONF_PAYLOAD_ON), ""))] = str
            schema[vol.Optional(CONF_PAYLOAD_OFF, default=_text_default(ex.get(CONF_PAYLOAD_OFF), ""))] = str

        # Type-specific
        if entry_type == ENTRY_TYPE_GPIO:
            self._gpio_entity_schema(schema, platform, ex)
        elif entry_type == ENTRY_TYPE_COMMAND:
            self._command_entity_schema(schema, platform, ex)
        elif entry_type == ENTRY_TYPE_REST:
            self._rest_entity_schema(schema, platform, ex)

        return vol.Schema(schema)

    def _gpio_entity_schema(self, schema: dict[Any, Any], platform: str, ex: dict[str, Any]) -> None:
        if platform == PLATFORM_COVER:
            schema[vol.Required(CONF_GPIO_COVER_OPEN_PIN, default=_int_default(ex.get(CONF_GPIO_COVER_OPEN_PIN), 0))] = selector.NumberSelector(
                selector.NumberSelectorConfig(min=0, max=1024, step=1, mode=selector.NumberSelectorMode.BOX)
            )
            schema[vol.Required(CONF_GPIO_COVER_CLOSE_PIN, default=_int_default(ex.get(CONF_GPIO_COVER_CLOSE_PIN), 0))] = selector.NumberSelector(
                selector.NumberSelectorConfig(min=0, max=1024, step=1, mode=selector.NumberSelectorMode.BOX)
            )
            schema[vol.Optional(CONF_GPIO_COVER_STOP_PIN, default=_int_default(ex.get(CONF_GPIO_COVER_STOP_PIN), 0))] = selector.NumberSelector(
                selector.NumberSelectorConfig(min=0, max=1024, step=1, mode=selector.NumberSelectorMode.BOX)
            )
            schema[vol.Optional(CONF_GPIO_COVER_PULSE_MS, default=_int_default(ex.get(CONF_GPIO_COVER_PULSE_MS), 500))] = selector.NumberSelector(
                selector.NumberSelectorConfig(min=50, max=10000, step=10, mode=selector.NumberSelectorMode.BOX)
            )
            schema[vol.Optional(CONF_GPIO_COVER_ACTIVE_LOW, default=bool(ex.get(CONF_GPIO_COVER_ACTIVE_LOW, False)))] = bool
            return

        schema[vol.Required(CONF_GPIO_PIN, default=_int_default(ex.get(CONF_GPIO_PIN), 0))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=0, max=1024, step=1, mode=selector.NumberSelectorMode.BOX)
        )
        if platform == PLATFORM_SWITCH:
            schema[vol.Optional(CONF_GPIO_DIRECTION, default=_text_default(ex.get(CONF_GPIO_DIRECTION), GPIO_DIRECTION_OUT))] = selector.SelectSelector(
                selector.SelectSelectorConfig(options=[GPIO_DIRECTION_OUT, GPIO_DIRECTION_IN], mode=selector.SelectSelectorMode.DROPDOWN)
            )
            schema[vol.Optional(CONF_GPIO_INITIAL, default=bool(ex.get(CONF_GPIO_INITIAL, False)))] = bool
            schema[vol.Optional(CONF_GPIO_PULSE_MS, default=_int_default(ex.get(CONF_GPIO_PULSE_MS), 0))] = selector.NumberSelector(
                selector.NumberSelectorConfig(min=0, max=10000, step=10, mode=selector.NumberSelectorMode.BOX)
            )
        else:
            schema[vol.Optional(CONF_GPIO_DIRECTION, default=_text_default(ex.get(CONF_GPIO_DIRECTION), GPIO_DIRECTION_IN))] = selector.SelectSelector(
                selector.SelectSelectorConfig(options=[GPIO_DIRECTION_IN, GPIO_DIRECTION_OUT], mode=selector.SelectSelectorMode.DROPDOWN)
            )
        schema[vol.Optional(CONF_GPIO_PULL, default=_text_default(ex.get(CONF_GPIO_PULL), GPIO_PULL_NONE))] = selector.SelectSelector(
            selector.SelectSelectorConfig(options=[GPIO_PULL_NONE, GPIO_PULL_UP, GPIO_PULL_DOWN], mode=selector.SelectSelectorMode.DROPDOWN)
        )
        schema[vol.Optional(CONF_GPIO_ACTIVE_LOW, default=bool(ex.get(CONF_GPIO_ACTIVE_LOW, False)))] = bool

    def _command_entity_schema(self, schema: dict[Any, Any], platform: str, ex: dict[str, Any]) -> None:
        txt = selector.TextSelector(selector.TextSelectorConfig(multiline=False))
        if platform in (PLATFORM_SENSOR, PLATFORM_BINARY_SENSOR):
            schema[vol.Optional(CONF_COMMAND, default=_text_default(ex.get(CONF_COMMAND), ""))] = txt
            schema[vol.Optional(CONF_COMMAND_STATE, default=_text_default(ex.get(CONF_COMMAND_STATE), ""))] = txt
        elif platform == PLATFORM_SWITCH:
            schema[vol.Optional(CONF_COMMAND_STATE, default=_text_default(ex.get(CONF_COMMAND_STATE), ""))] = txt
            schema[vol.Optional(CONF_COMMAND_ON, default=_text_default(ex.get(CONF_COMMAND_ON), ""))] = txt
            schema[vol.Optional(CONF_COMMAND_OFF, default=_text_default(ex.get(CONF_COMMAND_OFF), ""))] = txt
        elif platform == PLATFORM_BUTTON:
            schema[vol.Optional(CONF_COMMAND_PAYLOAD, default=_text_default(ex.get(CONF_COMMAND_PAYLOAD), ""))] = txt
            schema[vol.Optional(CONF_COMMAND_ON, default=_text_default(ex.get(CONF_COMMAND_ON), ""))] = txt
        elif platform == PLATFORM_COVER:
            schema[vol.Optional(CONF_COMMAND_STATE, default=_text_default(ex.get(CONF_COMMAND_STATE), ""))] = txt
            schema[vol.Optional(CONF_COMMAND_OPEN, default=_text_default(ex.get(CONF_COMMAND_OPEN), ""))] = txt
            schema[vol.Optional(CONF_COMMAND_CLOSE, default=_text_default(ex.get(CONF_COMMAND_CLOSE), ""))] = txt
            schema[vol.Optional(CONF_COMMAND_STOP, default=_text_default(ex.get(CONF_COMMAND_STOP), ""))] = txt

    def _rest_entity_schema(self, schema: dict[Any, Any], platform: str, ex: dict[str, Any]) -> None:
        txt = selector.TextSelector(selector.TextSelectorConfig(multiline=False))
        multi = selector.TextSelector(selector.TextSelectorConfig(multiline=True))
        method_sel = selector.SelectSelector(selector.SelectSelectorConfig(options=HTTP_METHODS, mode=selector.SelectSelectorMode.DROPDOWN))
        if platform in (PLATFORM_SENSOR, PLATFORM_BINARY_SENSOR):
            schema[vol.Optional(CONF_URL, default=_text_default(ex.get(CONF_URL), ""))] = txt
            schema[vol.Optional(CONF_METHOD, default=_text_default(ex.get(CONF_METHOD), "GET"))] = method_sel
            schema[vol.Optional(CONF_HEADERS, default=_text_default(ex.get(CONF_HEADERS), ""))] = multi
            schema[vol.Optional(CONF_BODY, default=_text_default(ex.get(CONF_BODY), ""))] = multi
            schema[vol.Optional(CONF_STATE_URL, default=_text_default(ex.get(CONF_STATE_URL), ""))] = txt
            schema[vol.Optional(CONF_STATE_METHOD, default=_text_default(ex.get(CONF_STATE_METHOD), "GET"))] = method_sel
            schema[vol.Optional(CONF_STATE_HEADERS, default=_text_default(ex.get(CONF_STATE_HEADERS), ""))] = multi
            schema[vol.Optional(CONF_STATE_BODY, default=_text_default(ex.get(CONF_STATE_BODY), ""))] = multi
        elif platform == PLATFORM_SWITCH:
            schema[vol.Optional(CONF_STATE_URL, default=_text_default(ex.get(CONF_STATE_URL), ""))] = txt
            schema[vol.Optional(CONF_STATE_METHOD, default=_text_default(ex.get(CONF_STATE_METHOD), "GET"))] = method_sel
            schema[vol.Optional(CONF_STATE_HEADERS, default=_text_default(ex.get(CONF_STATE_HEADERS), ""))] = multi
            schema[vol.Optional(CONF_STATE_BODY, default=_text_default(ex.get(CONF_STATE_BODY), ""))] = multi
            schema[vol.Optional(CONF_ON_URL, default=_text_default(ex.get(CONF_ON_URL), ""))] = txt
            schema[vol.Optional(CONF_ON_METHOD, default=_text_default(ex.get(CONF_ON_METHOD), "POST"))] = method_sel
            schema[vol.Optional(CONF_ON_BODY, default=_text_default(ex.get(CONF_ON_BODY), ""))] = multi
            schema[vol.Optional(CONF_OFF_URL, default=_text_default(ex.get(CONF_OFF_URL), ""))] = txt
            schema[vol.Optional(CONF_OFF_METHOD, default=_text_default(ex.get(CONF_OFF_METHOD), "POST"))] = method_sel
            schema[vol.Optional(CONF_OFF_BODY, default=_text_default(ex.get(CONF_OFF_BODY), ""))] = multi
        elif platform == PLATFORM_BUTTON:
            schema[vol.Optional(CONF_COMMAND_URL, default=_text_default(ex.get(CONF_COMMAND_URL), ""))] = txt
            schema[vol.Optional(CONF_COMMAND_METHOD, default=_text_default(ex.get(CONF_COMMAND_METHOD), "POST"))] = method_sel
            schema[vol.Optional(CONF_COMMAND_HEADERS, default=_text_default(ex.get(CONF_COMMAND_HEADERS), ""))] = multi
            schema[vol.Optional(CONF_COMMAND_BODY, default=_text_default(ex.get(CONF_COMMAND_BODY), ""))] = multi
        elif platform == PLATFORM_COVER:
            schema[vol.Optional(CONF_STATE_URL, default=_text_default(ex.get(CONF_STATE_URL), ""))] = txt
            schema[vol.Optional(CONF_STATE_METHOD, default=_text_default(ex.get(CONF_STATE_METHOD), "GET"))] = method_sel
            schema[vol.Optional(CONF_STATE_HEADERS, default=_text_default(ex.get(CONF_STATE_HEADERS), ""))] = multi
            schema[vol.Optional(CONF_STATE_BODY, default=_text_default(ex.get(CONF_STATE_BODY), ""))] = multi
            schema[vol.Optional(CONF_OPEN_URL, default=_text_default(ex.get(CONF_OPEN_URL), ""))] = txt
            schema[vol.Optional(CONF_OPEN_METHOD, default=_text_default(ex.get(CONF_OPEN_METHOD), "POST"))] = method_sel
            schema[vol.Optional(CONF_OPEN_BODY, default=_text_default(ex.get(CONF_OPEN_BODY), ""))] = multi
            schema[vol.Optional(CONF_CLOSE_URL, default=_text_default(ex.get(CONF_CLOSE_URL), ""))] = txt
            schema[vol.Optional(CONF_CLOSE_METHOD, default=_text_default(ex.get(CONF_CLOSE_METHOD), "POST"))] = method_sel
            schema[vol.Optional(CONF_CLOSE_BODY, default=_text_default(ex.get(CONF_CLOSE_BODY), ""))] = multi
            schema[vol.Optional(CONF_STOP_URL, default=_text_default(ex.get(CONF_STOP_URL), ""))] = txt
            schema[vol.Optional(CONF_STOP_METHOD, default=_text_default(ex.get(CONF_STOP_METHOD), "POST"))] = method_sel
            schema[vol.Optional(CONF_STOP_BODY, default=_text_default(ex.get(CONF_STOP_BODY), ""))] = multi


def _int_default(value: Any, fallback: int) -> int:
    try:
        if value is None or value == "":
            return fallback
        return int(value)
    except Exception:  # noqa: BLE001
        return fallback
