"""GPIO backend abstraction.

Primary backend: local libgpiod (gpiod >= 2.x).
Optional backend: remote pigpio (pigpio Python package, remote pigpiod).
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Any

from .const import (
    GPIO_BACKEND_GPIOD,
    GPIO_BACKEND_REMOTE_PIGPIO,
    GPIO_PULL_DOWN,
    GPIO_PULL_NONE,
    GPIO_PULL_UP,
)

_LOGGER = logging.getLogger(__name__)


class GpioError(RuntimeError):
    """Base GPIO error."""


@dataclass
class GpioPinConfig:
    """Configuration for a GPIO pin."""

    pin: int
    direction: str  # "in" or "out"
    active_low: bool = False
    pull: str = "none"
    initial: bool | None = None


class GpioBackend:
    """Abstract GPIO backend."""

    name: str = "base"

    async def async_setup(self) -> None:
        """Set up backend."""

    async def async_close(self) -> None:
        """Close backend."""

    async def async_read(self, pin: int) -> bool:
        """Read pin state."""

    async def async_write(self, pin: int, value: bool) -> None:
        """Write pin state."""

    async def async_pulse(self, pin: int, value: bool, pulse_ms: int) -> None:
        """Write a value for pulse_ms then revert."""

    async def async_configure(self, config: GpioPinConfig) -> None:
        """Configure a pin."""


class GpiodBackend(GpioBackend):
    """Local GPIO backend using libgpiod v2."""

    name = GPIO_BACKEND_GPIOD

    def __init__(self, chip: str = "/dev/gpiochip0") -> None:
        self._chip_path = chip
        self._chip: Any = None
        self._requests: dict[int, Any] = {}
        self._configs: dict[int, GpioPinConfig] = {}
        self._lock = asyncio.Lock()

    async def async_setup(self) -> None:
        await asyncio.to_thread(self._setup_sync)

    def _setup_sync(self) -> None:
        try:
            import gpiod  # pylint: disable=import-outside-toplevel
        except Exception as err:  # noqa: BLE001
            raise GpioError(
                "gpiod (libgpiod Python bindings) is not available. "
                "Install python3-libgpiod/gpiod and ensure /dev/gpiochip* is accessible."
            ) from err
        try:
            self._chip = gpiod.Chip(self._chip_path)
        except Exception as err:  # noqa: BLE001
            raise GpioError(f"Failed to open GPIO chip {self._chip_path}: {err}") from err
        _LOGGER.info("Opened GPIO chip %s", self._chip_path)

    async def async_close(self) -> None:
        async with self._lock:
            await asyncio.to_thread(self._close_sync)

    def _close_sync(self) -> None:
        for pin, req in list(self._requests.items()):
            try:
                req.release()
            except Exception:  # noqa: BLE001
                _LOGGER.debug("Failed to release GPIO line %s", pin, exc_info=True)
        self._requests.clear()
        if self._chip is not None:
            try:
                self._chip.close()
            except Exception:  # noqa: BLE001
                _LOGGER.debug("Failed to close GPIO chip", exc_info=True)
            self._chip = None

    async def async_configure(self, config: GpioPinConfig) -> None:
        async with self._lock:
            await asyncio.to_thread(self._configure_sync, config)

    def _configure_sync(self, config: GpioPinConfig) -> None:
        if self._chip is None:
            raise GpioError("GPIO chip is not open")

        try:
            import gpiod  # pylint: disable=import-outside-toplevel
            from gpiod.line import Direction, Value, Bias  # pylint: disable=import-outside-toplevel
        except Exception as err:  # noqa: BLE001
            raise GpioError(f"gpiod v2 imports failed: {err}") from err

        # Release existing request for this pin
        old = self._requests.pop(config.pin, None)
        if old is not None:
            try:
                old.release()
            except Exception:  # noqa: BLE001
                pass

        direction = Direction.OUTPUT if config.direction == "out" else Direction.INPUT
        bias = Bias.AS_IS
        if config.pull == GPIO_PULL_UP:
            bias = Bias.PULL_UP
        elif config.pull == GPIO_PULL_DOWN:
            bias = Bias.PULL_DOWN

        settings_kwargs: dict[str, Any] = {
            "direction": direction,
            "bias": bias,
        }
        if config.active_low:
            settings_kwargs["active_low"] = True
        if direction == Direction.OUTPUT:
            initial = config.initial if config.initial is not None else False
            settings_kwargs["output_value"] = Value.ACTIVE if initial else Value.INACTIVE

        try:
            line_settings = gpiod.LineSettings(**settings_kwargs)
        except Exception as first_err:  # noqa: BLE001
            # Fallback for minor API differences: build minimal settings, then
            # apply attributes explicitly. Never silently drop requested bias/active_low.
            try:
                line_settings = gpiod.LineSettings(direction=direction)
            except Exception as err:  # noqa: BLE001
                raise GpioError(
                    f"Failed to create GPIO line settings for pin {config.pin}: {err}"
                ) from err

            for attr, attr_value, required in (
                ("bias", bias, config.pull != GPIO_PULL_NONE),
                ("active_low", True, bool(config.active_low)),
                (
                    "output_value",
                    Value.ACTIVE
                    if (config.initial if config.initial is not None else False)
                    else Value.INACTIVE,
                    direction == Direction.OUTPUT,
                ),
            ):
                if not required and attr != "bias":
                    continue
                try:
                    setattr(line_settings, attr, attr_value)
                except Exception as err:  # noqa: BLE001
                    if required:
                        raise GpioError(
                            f"GPIO line settings attribute '{attr}' is unsupported for pin {config.pin}: {err}"
                        ) from err
                    _LOGGER.debug(
                        "Could not set optional GPIO attribute %s for pin %s: %s",
                        attr,
                        config.pin,
                        err,
                    )

        try:
            req = self._chip.request_lines(
                consumer="ha_gpio_command_rest",
                config={config.pin: line_settings},
            )
        except Exception as err:  # noqa: BLE001
            raise GpioError(f"Failed to request GPIO line {config.pin}: {err}") from err

        self._requests[config.pin] = req
        self._configs[config.pin] = config
        _LOGGER.debug("Configured GPIO pin %s as %s", config.pin, config.direction)

    async def async_read(self, pin: int) -> bool:
        async with self._lock:
            return await asyncio.to_thread(self._read_sync, pin)

    def _read_sync(self, pin: int) -> bool:
        req = self._requests.get(pin)
        if req is None:
            raise GpioError(f"GPIO pin {pin} is not configured")
        try:
            from gpiod.line import Value  # pylint: disable=import-outside-toplevel
            val = req.get_value(pin)
            return val == Value.ACTIVE
        except Exception as err:  # noqa: BLE001
            raise GpioError(f"Failed to read GPIO pin {pin}: {err}") from err

    async def async_write(self, pin: int, value: bool) -> None:
        async with self._lock:
            await asyncio.to_thread(self._write_sync, pin, value)

    def _write_sync(self, pin: int, value: bool) -> None:
        req = self._requests.get(pin)
        if req is None:
            raise GpioError(f"GPIO pin {pin} is not configured")
        try:
            from gpiod.line import Value  # pylint: disable=import-outside-toplevel
            req.set_value(pin, Value.ACTIVE if value else Value.INACTIVE)
        except Exception as err:  # noqa: BLE001
            raise GpioError(f"Failed to write GPIO pin {pin}: {err}") from err

    async def async_pulse(self, pin: int, value: bool, pulse_ms: int) -> None:
        await self.async_write(pin, value)
        await asyncio.sleep(max(pulse_ms, 0) / 1000.0)
        await self.async_write(pin, not value)


class RemotePigpioBackend(GpioBackend):
    """Optional remote GPIO backend via pigpio daemon."""

    name = GPIO_BACKEND_REMOTE_PIGPIO

    def __init__(self, host: str = "localhost", port: int = 8888) -> None:
        self._host = host
        self._port = port
        self._pi: Any = None
        self._configs: dict[int, GpioPinConfig] = {}
        self._lock = asyncio.Lock()

    async def async_setup(self) -> None:
        await asyncio.to_thread(self._setup_sync)

    def _setup_sync(self) -> None:
        try:
            import pigpio  # pylint: disable=import-outside-toplevel
        except Exception as err:  # noqa: BLE001
            raise GpioError(
                "pigpio Python package is not available. Install it to use remote pigpio backend."
            ) from err
        pi = pigpio.pi(self._host, self._port)
        if not pi.connected:
            raise GpioError(f"Failed to connect to pigpiod at {self._host}:{self._port}")
        self._pi = pi
        _LOGGER.info("Connected to pigpiod at %s:%s", self._host, self._port)

    async def async_close(self) -> None:
        async with self._lock:
            await asyncio.to_thread(self._close_sync)

    def _close_sync(self) -> None:
        if self._pi is not None:
            try:
                self._pi.stop()
            except Exception:  # noqa: BLE001
                _LOGGER.debug("Failed to stop pigpio connection", exc_info=True)
            self._pi = None

    async def async_configure(self, config: GpioPinConfig) -> None:
        async with self._lock:
            await asyncio.to_thread(self._configure_sync, config)

    def _configure_sync(self, config: GpioPinConfig) -> None:
        if self._pi is None:
            raise GpioError("pigpio is not connected")
        try:
            import pigpio  # pylint: disable=import-outside-toplevel
        except Exception as err:  # noqa: BLE001
            raise GpioError(f"pigpio import failed: {err}") from err

        if config.direction == "out":
            self._pi.set_mode(config.pin, pigpio.OUTPUT)
            initial = config.initial if config.initial is not None else False
            if config.active_low:
                initial = not initial
            self._pi.write(config.pin, 1 if initial else 0)
        else:
            self._pi.set_mode(config.pin, pigpio.INPUT)
            pull = pigpio.PUD_OFF
            if config.pull == GPIO_PULL_UP:
                pull = pigpio.PUD_UP
            elif config.pull == GPIO_PULL_DOWN:
                pull = pigpio.PUD_DOWN
            self._pi.set_pull_up_down(config.pin, pull)
        self._configs[config.pin] = config

    def _logical_to_physical(self, pin: int, value: bool) -> int:
        cfg = self._configs.get(pin)
        if cfg and cfg.active_low:
            value = not value
        return 1 if value else 0

    def _physical_to_logical(self, pin: int, value: int) -> bool:
        logical = bool(value)
        cfg = self._configs.get(pin)
        if cfg and cfg.active_low:
            logical = not logical
        return logical

    async def async_read(self, pin: int) -> bool:
        async with self._lock:
            return await asyncio.to_thread(self._read_sync, pin)

    def _read_sync(self, pin: int) -> bool:
        if self._pi is None:
            raise GpioError("pigpio is not connected")
        val = self._pi.read(pin)
        if val < 0:
            raise GpioError(f"pigpio read failed for pin {pin}: {val}")
        return self._physical_to_logical(pin, val)

    async def async_write(self, pin: int, value: bool) -> None:
        async with self._lock:
            await asyncio.to_thread(self._write_sync, pin, value)

    def _write_sync(self, pin: int, value: bool) -> None:
        if self._pi is None:
            raise GpioError("pigpio is not connected")
        phys = self._logical_to_physical(pin, value)
        res = self._pi.write(pin, phys)
        if res != 0:
            raise GpioError(f"pigpio write failed for pin {pin}: {res}")

    async def async_pulse(self, pin: int, value: bool, pulse_ms: int) -> None:
        await self.async_write(pin, value)
        await asyncio.sleep(max(pulse_ms, 0) / 1000.0)
        await self.async_write(pin, not value)


async def create_gpio_backend(
    backend: str,
    *,
    chip: str = "/dev/gpiochip0",
    host: str = "localhost",
    port: int = 8888,
) -> GpioBackend:
    """Create and set up a GPIO backend."""
    if backend == GPIO_BACKEND_REMOTE_PIGPIO:
        inst: GpioBackend = RemotePigpioBackend(host=host, port=port)
    else:
        inst = GpiodBackend(chip=chip)
    await inst.async_setup()
    return inst
