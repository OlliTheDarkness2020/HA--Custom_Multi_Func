"""Base entity for GPIO, Command & REST integration."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    ATTR_DEBUG_MODE,
    ATTR_EXIT_CODE,
    ATTR_LAST_ERROR,
    ATTR_LAST_UPDATE,
    ATTR_RAW_RESPONSE,
    ATTR_RAW_STDERR,
    ATTR_RAW_STDOUT,
    ATTR_RESPONSE_HEADERS,
    ATTR_SOURCE,
    ATTR_STATUS_CODE,
    CONF_ENTITY_ID_KEY,
    CONF_ENTITY_NAME,
    CONF_ENTITY_PLATFORM,
    DOMAIN,
)
from .coordinator import EntityResult, GCRCoordinator
from .util import redact_debug_value, redact_sensitive


class GCREntity(CoordinatorEntity[GCRCoordinator]):
    """Base class for integration entities."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: GCRCoordinator,
        entity_config: dict[str, Any],
        entry_title: str,
    ) -> None:
        super().__init__(coordinator)
        self._entity_config = entity_config
        self._entry_title = entry_title
        uid = str(entity_config.get(CONF_ENTITY_ID_KEY, "unknown"))
        self._uid = uid
        self._attr_unique_id = f"{coordinator.entry_id}_{uid}"
        self._attr_name = str(entity_config.get(CONF_ENTITY_NAME) or uid)
        platform = entity_config.get(CONF_ENTITY_PLATFORM, "unknown")
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.entry_id)},
            name=entry_title,
            manufacturer="GPIO Command REST",
            model=str(coordinator.entry_data.get("entry_type", "unknown")).upper(),
        )

    @property
    def entity_config(self) -> dict[str, Any]:
        return self._entity_config

    @property
    def uid(self) -> str:
        return self._uid

    @property
    def debug_mode(self) -> bool:
        return self.coordinator.debug_mode

    @property
    def entity_result(self) -> EntityResult | None:
        data = self.coordinator.data or {}
        result = data.get(self._uid)
        if isinstance(result, EntityResult):
            return result
        return None

    @property
    def available(self) -> bool:
        result = self.entity_result
        if result is None:
            return True
        # In debug mode we still want the entity visible; availability reflects read success.
        return result.ok or result.value is not None or self.debug_mode

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        attrs: dict[str, Any] = {
            ATTR_DEBUG_MODE: self.debug_mode,
            ATTR_SOURCE: self.coordinator.entry_data.get("entry_type"),
        }
        result = self.entity_result
        if result is None:
            return attrs

        if result.error:
            attrs[ATTR_LAST_ERROR] = redact_sensitive(result.error)
        if result.status_code is not None:
            attrs[ATTR_STATUS_CODE] = result.status_code
        if result.exit_code is not None:
            attrs[ATTR_EXIT_CODE] = result.exit_code

        # In debug mode, expose raw payloads for inspection.
        if self.debug_mode:
            if result.raw is not None:
                attrs[ATTR_RAW_RESPONSE] = redact_debug_value(_safe_attr_value(result.raw))
            if result.stdout is not None:
                attrs[ATTR_RAW_STDOUT] = redact_sensitive(result.stdout)
            if result.stderr is not None:
                attrs[ATTR_RAW_STDERR] = redact_sensitive(result.stderr)
            if result.headers is not None:
                attrs[ATTR_RESPONSE_HEADERS] = redact_debug_value(result.headers)

        return attrs

    def _is_action_blocked(self) -> bool:
        """Return True if actions are blocked by debug mode."""
        return self.debug_mode


def _safe_attr_value(value: Any) -> Any:
    """Make sure attribute value is JSON/HA friendly."""
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if isinstance(value, (list, dict)):
        try:
            # Ensure serializable; keep structure.
            import json  # pylint: disable=import-outside-toplevel

            json.dumps(value)
            return value
        except Exception:  # noqa: BLE001
            return str(value)
    return str(value)
