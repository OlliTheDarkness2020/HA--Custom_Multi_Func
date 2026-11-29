"""Switch platform for GPIO, Command & REST integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    CONF_DEVICE_CLASS,
    CONF_ENTITY_PLATFORM,
    CONF_ICON,
    CONF_INVERT,
    CONF_PAYLOAD_OFF,
    CONF_PAYLOAD_ON,
    PLATFORM_SWITCH,
)
from .coordinator import GCRCoordinator
from .entity import GCREntity
from .util import parse_bool_like


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up switch entities."""
    coordinator: GCRCoordinator = entry.runtime_data
    entities: list[GCRSwitch] = []
    for ent in coordinator.entities:
        if ent.get(CONF_ENTITY_PLATFORM) == PLATFORM_SWITCH:
            entities.append(GCRSwitch(coordinator, ent, entry.title))
    if entities:
        async_add_entities(entities)


class GCRSwitch(GCREntity, SwitchEntity):
    """Switch entity."""

    def __init__(self, coordinator: GCRCoordinator, entity_config: dict[str, Any], entry_title: str) -> None:
        super().__init__(coordinator, entity_config, entry_title)
        self._attr_icon = entity_config.get(CONF_ICON)
        device_class = entity_config.get(CONF_DEVICE_CLASS)
        if device_class:
            self._attr_device_class = device_class
        self._attr_assumed_state = self._compute_assumed_state()

    def _compute_assumed_state(self) -> bool:
        from .const import CONF_COMMAND, CONF_COMMAND_STATE, CONF_STATE_URL, CONF_URL
        if self.coordinator.entry_data.get("entry_type") == "command":
            return not bool(
                self.entity_config.get(CONF_COMMAND_STATE)
                or self.entity_config.get(CONF_COMMAND)
            )
        if self.coordinator.entry_data.get("entry_type") == "rest":
            return not bool(
                self.entity_config.get(CONF_STATE_URL)
                or self.entity_config.get(CONF_URL)
            )
        return False

    @property
    def is_on(self) -> bool | None:
        result = self.entity_result
        if result is None:
            return None
        value = parse_bool_like(
            result.value,
            payload_on=self.entity_config.get(CONF_PAYLOAD_ON),
            payload_off=self.entity_config.get(CONF_PAYLOAD_OFF),
        )
        if value is None:
            return None
        if self.entity_config.get(CONF_INVERT):
            return not value
        return value

    async def async_turn_on(self, **kwargs: Any) -> None:
        result = await self.coordinator.async_execute_entity_action(self.entity_config, "turn_on")
        if not result.ok:
            raise HomeAssistantError(result.error or "Failed to turn on")
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        result = await self.coordinator.async_execute_entity_action(self.entity_config, "turn_off")
        if not result.ok:
            raise HomeAssistantError(result.error or "Failed to turn off")
        await self.coordinator.async_request_refresh()
