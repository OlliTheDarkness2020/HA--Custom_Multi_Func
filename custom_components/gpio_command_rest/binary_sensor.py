"""Binary sensor platform for GPIO, Command & REST integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    CONF_DEVICE_CLASS,
    CONF_ENTITY_PLATFORM,
    CONF_ICON,
    CONF_INVERT,
    CONF_PAYLOAD_OFF,
    CONF_PAYLOAD_ON,
    DOMAIN,
    PLATFORM_BINARY_SENSOR,
)
from .coordinator import GCRCoordinator
from .entity import GCREntity
from .util import parse_bool_like


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up binary sensor entities."""
    coordinator: GCRCoordinator = entry.runtime_data
    entities: list[GCRBinarySensor] = []
    for ent in coordinator.entities:
        if ent.get(CONF_ENTITY_PLATFORM) == PLATFORM_BINARY_SENSOR:
            entities.append(GCRBinarySensor(coordinator, ent, entry.title))
    if entities:
        async_add_entities(entities)


class GCRBinarySensor(GCREntity, BinarySensorEntity):
    """Binary sensor entity."""

    def __init__(self, coordinator: GCRCoordinator, entity_config: dict[str, Any], entry_title: str) -> None:
        super().__init__(coordinator, entity_config, entry_title)
        self._attr_icon = entity_config.get(CONF_ICON)
        device_class = entity_config.get(CONF_DEVICE_CLASS)
        if device_class:
            self._attr_device_class = device_class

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
