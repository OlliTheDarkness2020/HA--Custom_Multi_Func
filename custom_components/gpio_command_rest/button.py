"""Button platform for GPIO, Command & REST integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    CONF_DEVICE_CLASS,
    CONF_ENTITY_PLATFORM,
    CONF_ICON,
    PLATFORM_BUTTON,
)
from .coordinator import GCRCoordinator
from .entity import GCREntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up button entities."""
    coordinator: GCRCoordinator = entry.runtime_data
    entities: list[GCRButton] = []
    for ent in coordinator.entities:
        if ent.get(CONF_ENTITY_PLATFORM) == PLATFORM_BUTTON:
            entities.append(GCRButton(coordinator, ent, entry.title))
    if entities:
        async_add_entities(entities)


class GCRButton(GCREntity, ButtonEntity):
    """Button entity."""

    def __init__(self, coordinator: GCRCoordinator, entity_config: dict[str, Any], entry_title: str) -> None:
        super().__init__(coordinator, entity_config, entry_title)
        self._attr_icon = entity_config.get(CONF_ICON)
        device_class = entity_config.get(CONF_DEVICE_CLASS)
        if device_class:
            self._attr_device_class = device_class

    async def async_press(self) -> None:
        result = await self.coordinator.async_execute_entity_action(self.entity_config, "press")
        if not result.ok:
            raise HomeAssistantError(result.error or "Failed to press button")
        await self.coordinator.async_request_refresh()
