"""The GPIO, Command & REST integration."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady

from .const import (
    CONF_DEBUG_MODE,
    CONF_ENTITIES,
    CONF_ENTRY_TYPE,
    CONF_GPIO_BACKEND,
    CONF_GPIO_CHIP,
    DEFAULT_DEBUG_MODE,
    DOMAIN,
    ENTRY_TYPE_GPIO,
    GPIO_BACKEND_GPIOD,
    PLATFORMS,
)
from .coordinator import GCRCoordinator
from .gpio_backend import create_gpio_backend

_LOGGER = logging.getLogger(__name__)

type GCRConfigEntry = ConfigEntry[GCRCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: GCRConfigEntry) -> bool:
    """Set up GPIO, Command & REST from a config entry."""
    hass.data.setdefault(DOMAIN, {})

    entry_data = _merged_entry_data(entry)
    entities = list(entry_data.get(CONF_ENTITIES, []))

    coordinator = GCRCoordinator(
        hass, entry.entry_id, entry_data, entities, config_entry=entry
    )

    if entry_data.get(CONF_ENTRY_TYPE) == ENTRY_TYPE_GPIO:
        backend_name = entry_data.get(CONF_GPIO_BACKEND, GPIO_BACKEND_GPIOD)
        chip = entry_data.get(CONF_GPIO_CHIP, "/dev/gpiochip0")
        host = entry_data.get("gpio_host", "localhost")
        port = int(entry_data.get("gpio_port", 8888))
        try:
            coordinator.gpio_backend = await create_gpio_backend(
                backend_name, chip=chip, host=host, port=port
            )
        except Exception as err:  # noqa: BLE001
            _LOGGER.error("Failed to set up GPIO backend: %s", err)
            raise ConfigEntryNotReady(f"GPIO backend setup failed: {err}") from err

        # Pre-configure pins used by entities
        await _async_configure_gpio_entities(coordinator, entities)

    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator
    hass.data[DOMAIN][entry.entry_id] = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def _async_configure_gpio_entities(
    coordinator: GCRCoordinator, entities: list[dict[str, Any]]
) -> None:
    """Configure GPIO pins for all GPIO entities."""
    from .gpio_backend import GpioPinConfig  # pylint: disable=import-outside-toplevel
    from .const import (  # pylint: disable=import-outside-toplevel
        CONF_GPIO_ACTIVE_LOW,
        CONF_GPIO_COVER_ACTIVE_LOW,
        CONF_GPIO_COVER_CLOSE_PIN,
        CONF_GPIO_COVER_OPEN_PIN,
        CONF_GPIO_COVER_STOP_PIN,
        CONF_GPIO_DIRECTION,
        CONF_GPIO_INITIAL,
        CONF_GPIO_PIN,
        CONF_GPIO_PULL,
        CONF_GPIO_PULSE_MS,
        CONF_ENTITY_PLATFORM,
        GPIO_DIRECTION_IN,
        GPIO_DIRECTION_OUT,
        PLATFORM_COVER,
        PLATFORM_SWITCH,
        PLATFORM_BINARY_SENSOR,
    )

    for ent in entities:
        platform = ent.get(CONF_ENTITY_PLATFORM)
        try:
            if platform == PLATFORM_COVER:
                active_low = bool(ent.get(CONF_GPIO_COVER_ACTIVE_LOW, False))
                for pin_key in (
                    CONF_GPIO_COVER_OPEN_PIN,
                    CONF_GPIO_COVER_CLOSE_PIN,
                    CONF_GPIO_COVER_STOP_PIN,
                ):
                    pin = ent.get(pin_key)
                    if pin is None or pin == "":
                        continue
                    if pin_key == CONF_GPIO_COVER_STOP_PIN and int(pin) == 0:
                        continue
                    await coordinator.gpio_backend.async_configure(
                        GpioPinConfig(
                            pin=int(pin),
                            direction=GPIO_DIRECTION_OUT,
                            active_low=active_low,
                            initial=False,
                        )
                    )
                continue

            pin = ent.get(CONF_GPIO_PIN)
            if pin is None or pin == "":
                continue
            direction = ent.get(CONF_GPIO_DIRECTION)
            if not direction:
                if platform in (PLATFORM_SWITCH,):
                    direction = GPIO_DIRECTION_OUT
                elif platform in (PLATFORM_BINARY_SENSOR,):
                    direction = GPIO_DIRECTION_IN
                else:
                    direction = GPIO_DIRECTION_IN
            await coordinator.gpio_backend.async_configure(
                GpioPinConfig(
                    pin=int(pin),
                    direction=direction,
                    active_low=bool(ent.get(CONF_GPIO_ACTIVE_LOW, False)),
                    pull=str(ent.get(CONF_GPIO_PULL, "none")),
                    initial=ent.get(CONF_GPIO_INITIAL),
                )
            )
        except Exception:  # noqa: BLE001
            _LOGGER.exception("Failed to configure GPIO entity %s", ent.get("uid"))


async def async_unload_entry(hass: HomeAssistant, entry: GCRConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        coordinator: GCRCoordinator | None = hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
        if coordinator is None:
            coordinator = entry.runtime_data
        if coordinator and coordinator.gpio_backend is not None:
            try:
                await coordinator.gpio_backend.async_close()
            except Exception:  # noqa: BLE001
                _LOGGER.debug("Error closing GPIO backend", exc_info=True)
    return unload_ok


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Handle options update."""
    await hass.config_entries.async_reload(entry.entry_id)


def _merged_entry_data(entry: ConfigEntry) -> dict[str, Any]:
    """Merge entry data and options; options override data."""
    merged = {**entry.data, **entry.options}
    merged.setdefault(CONF_DEBUG_MODE, DEFAULT_DEBUG_MODE)
    merged.setdefault(CONF_ENTITIES, [])
    return merged
