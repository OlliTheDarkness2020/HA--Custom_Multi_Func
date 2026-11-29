"""Sensor platform for GPIO, Command & REST integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    CONF_DEVICE_CLASS,
    CONF_ENTITY_ID_KEY,
    CONF_ENTITY_NAME,
    CONF_ENTITY_PLATFORM,
    CONF_ICON,
    CONF_STATE_CLASS,
    CONF_UNIT_OF_MEASUREMENT,
    DOMAIN,
    PLATFORM_SENSOR,
)
from .coordinator import GCRCoordinator
from .entity import GCREntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up sensor entities."""
    coordinator: GCRCoordinator = entry.runtime_data
    entities: list[GCRSensor] = []
    for ent in coordinator.entities:
        if ent.get(CONF_ENTITY_PLATFORM) == PLATFORM_SENSOR:
            entities.append(GCRSensor(coordinator, ent, entry.title))
    if entities:
        async_add_entities(entities)


class GCRSensor(GCREntity, SensorEntity):
    """Sensor entity."""

    def __init__(self, coordinator: GCRCoordinator, entity_config: dict[str, Any], entry_title: str) -> None:
        super().__init__(coordinator, entity_config, entry_title)
        self._attr_native_unit_of_measurement = entity_config.get(CONF_UNIT_OF_MEASUREMENT)
        self._attr_icon = entity_config.get(CONF_ICON)
        device_class = entity_config.get(CONF_DEVICE_CLASS)
        if device_class:
            self._attr_device_class = device_class
        state_class = entity_config.get(CONF_STATE_CLASS)
        if state_class:
            self._attr_state_class = state_class

    @property
    def native_value(self) -> Any:
        result = self.entity_result
        if result is None:
            return None
        value = result.value
        if isinstance(value, (dict, list)):
            import json
            return json.dumps(value, ensure_ascii=False)
        return value
