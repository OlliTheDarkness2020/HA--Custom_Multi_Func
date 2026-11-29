"""Cover platform for GPIO, Command & REST integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.cover import CoverEntity, CoverEntityFeature
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    CONF_COMMAND_STOP,
    CONF_DEVICE_CLASS,
    CONF_ENTITY_PLATFORM,
    CONF_GPIO_COVER_STOP_PIN,
    CONF_ICON,
    CONF_PAYLOAD_OFF,
    CONF_PAYLOAD_ON,
    CONF_STOP_URL,
    PLATFORM_COVER,
)
from .coordinator import GCRCoordinator
from .entity import GCREntity
from .util import parse_bool_like


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up cover entities."""
    coordinator: GCRCoordinator = entry.runtime_data
    entities: list[GCRCover] = []
    for ent in coordinator.entities:
        if ent.get(CONF_ENTITY_PLATFORM) == PLATFORM_COVER:
            entities.append(GCRCover(coordinator, ent, entry.title))
    if entities:
        async_add_entities(entities)


class GCRCover(GCREntity, CoverEntity):
    """Cover entity."""

    def __init__(self, coordinator: GCRCoordinator, entity_config: dict[str, Any], entry_title: str) -> None:
        super().__init__(coordinator, entity_config, entry_title)
        self._attr_icon = entity_config.get(CONF_ICON)
        device_class = entity_config.get(CONF_DEVICE_CLASS)
        if device_class:
            self._attr_device_class = device_class

        features = CoverEntityFeature.OPEN | CoverEntityFeature.CLOSE
        # Add STOP if a stop command/pin is configured
        if self._has_stop():
            features |= CoverEntityFeature.STOP
        self._attr_supported_features = features

    def _has_stop(self) -> bool:
        ent = self.entity_config
        return bool(
            ent.get(CONF_COMMAND_STOP)
            or ent.get(CONF_STOP_URL)
            or ent.get(CONF_GPIO_COVER_STOP_PIN)
        )

    @property
    def is_closed(self) -> bool | None:
        result = self.entity_result
        if result is None:
            return None
        value = parse_bool_like(
            result.value,
            payload_on=self.entity_config.get(CONF_PAYLOAD_ON),
            payload_off=self.entity_config.get(CONF_PAYLOAD_OFF),
        )
        # Convention: payload_on/on/true means open; closed is inverse.
        # If the user configures payload_on as "closed", invert logic via naming is ambiguous,
        # so we treat True as "open" by default.
        if value is None:
            return None
        # value True => open => not closed
        return not value

    async def async_open_cover(self, **kwargs: Any) -> None:
        result = await self.coordinator.async_execute_entity_action(self.entity_config, "open")
        if not result.ok:
            raise HomeAssistantError(result.error or "Failed to open cover")
        await self.coordinator.async_request_refresh()

    async def async_close_cover(self, **kwargs: Any) -> None:
        result = await self.coordinator.async_execute_entity_action(self.entity_config, "close")
        if not result.ok:
            raise HomeAssistantError(result.error or "Failed to close cover")
        await self.coordinator.async_request_refresh()

    async def async_stop_cover(self, **kwargs: Any) -> None:
        result = await self.coordinator.async_execute_entity_action(self.entity_config, "stop")
        if not result.ok:
            raise HomeAssistantError(result.error or "Failed to stop cover")
        await self.coordinator.async_request_refresh()
