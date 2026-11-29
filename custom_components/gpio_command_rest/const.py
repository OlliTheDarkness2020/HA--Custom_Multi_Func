"""Constants for the GPIO, Command & REST integration."""

from __future__ import annotations

from homeassistant.const import Platform

DOMAIN = "gpio_command_rest"

# Platforms we support
PLATFORMS: list[Platform] = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.SWITCH,
    Platform.COVER,
    Platform.BUTTON,
]

# Integration / entry types
CONF_ENTRY_TYPE = "entry_type"
ENTRY_TYPE_GPIO = "gpio"
ENTRY_TYPE_COMMAND = "command"
ENTRY_TYPE_REST = "rest"

ENTRY_TYPES = [ENTRY_TYPE_GPIO, ENTRY_TYPE_COMMAND, ENTRY_TYPE_REST]

# Common config keys
CONF_NAME = "name"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_TIMEOUT = "timeout"
CONF_DEBUG_MODE = "debug_mode"
CONF_VERIFY_SSL = "verify_ssl"
CONF_ENTITIES = "entities"

# Defaults
DEFAULT_SCAN_INTERVAL = 30  # seconds
DEFAULT_TIMEOUT = 10  # seconds
DEFAULT_DEBUG_MODE = False
DEFAULT_VERIFY_SSL = True

# Entity definition keys
CONF_ENTITY_ID_KEY = "uid"
CONF_ENTITY_NAME = "name"
CONF_ENTITY_TYPE = "entity_type"
CONF_ENTITY_PLATFORM = "platform"
CONF_VALUE_TEMPLATE = "value_template"  # JSON path / dotted path
CONF_VALUE_TYPE = "value_type"
CONF_UNIT_OF_MEASUREMENT = "unit_of_measurement"
CONF_DEVICE_CLASS = "device_class"
CONF_STATE_CLASS = "state_class"
CONF_ICON = "icon"
CONF_INVERT = "invert"
CONF_PAYLOAD_ON = "payload_on"
CONF_PAYLOAD_OFF = "payload_off"

# Value types
VALUE_TYPE_STRING = "string"
VALUE_TYPE_NUMBER = "number"
VALUE_TYPE_BOOLEAN = "boolean"
VALUE_TYPE_JSON = "json"

# GPIO config
CONF_GPIO_BACKEND = "gpio_backend"
CONF_GPIO_CHIP = "gpio_chip"
CONF_GPIO_PIN = "gpio_pin"
CONF_GPIO_DIRECTION = "gpio_direction"
CONF_GPIO_PULL = "gpio_pull"
CONF_GPIO_INITIAL = "gpio_initial"
CONF_GPIO_PULSE_MS = "gpio_pulse_ms"
CONF_GPIO_ACTIVE_LOW = "gpio_active_low"

GPIO_BACKEND_GPIOD = "local_gpiod"
GPIO_BACKEND_REMOTE_PIGPIO = "remote_pigpio"

GPIO_DIRECTION_IN = "in"
GPIO_DIRECTION_OUT = "out"

GPIO_PULL_NONE = "none"
GPIO_PULL_UP = "up"
GPIO_PULL_DOWN = "down"

# GPIO cover
CONF_GPIO_COVER_OPEN_PIN = "gpio_cover_open_pin"
CONF_GPIO_COVER_CLOSE_PIN = "gpio_cover_close_pin"
CONF_GPIO_COVER_STOP_PIN = "gpio_cover_stop_pin"
CONF_GPIO_COVER_PULSE_MS = "gpio_cover_pulse_ms"
CONF_GPIO_COVER_ACTIVE_LOW = "gpio_cover_active_low"

# Command config
CONF_COMMAND = "command"
CONF_COMMAND_STATE = "command_state"
CONF_COMMAND_ON = "command_on"
CONF_COMMAND_OFF = "command_off"
CONF_COMMAND_OPEN = "command_open"
CONF_COMMAND_CLOSE = "command_close"
CONF_COMMAND_STOP = "command_stop"
CONF_COMMAND_PAYLOAD = "command_payload"

# REST config
CONF_URL = "url"
CONF_METHOD = "method"
CONF_HEADERS = "headers"
CONF_AUTH_TYPE = "auth_type"
CONF_USERNAME = "username"
CONF_PASSWORD = "password"
CONF_BEARER_TOKEN = "bearer_token"
CONF_API_KEY_HEADER = "api_key_header"
CONF_API_KEY_VALUE = "api_key_value"
CONF_BODY = "body"
CONF_STATE_URL = "state_url"
CONF_STATE_METHOD = "state_method"
CONF_STATE_BODY = "state_body"
CONF_STATE_HEADERS = "state_headers"
CONF_COMMAND_URL = "command_url"
CONF_COMMAND_METHOD = "command_method"
CONF_COMMAND_BODY = "command_body"
CONF_COMMAND_HEADERS = "command_headers"
CONF_ON_URL = "on_url"
CONF_ON_METHOD = "on_method"
CONF_ON_BODY = "on_body"
CONF_OFF_URL = "off_url"
CONF_OFF_METHOD = "off_method"
CONF_OFF_BODY = "off_body"
CONF_OPEN_URL = "open_url"
CONF_OPEN_METHOD = "open_method"
CONF_OPEN_BODY = "open_body"
CONF_CLOSE_URL = "close_url"
CONF_CLOSE_METHOD = "close_method"
CONF_CLOSE_BODY = "close_body"
CONF_STOP_URL = "stop_url"
CONF_STOP_METHOD = "stop_method"
CONF_STOP_BODY = "stop_body"

AUTH_NONE = "none"
AUTH_BASIC = "basic"
AUTH_BEARER = "bearer"
AUTH_API_KEY = "api_key"

HTTP_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE"]

# Entity platforms as string for config
PLATFORM_SENSOR = "sensor"
PLATFORM_BINARY_SENSOR = "binary_sensor"
PLATFORM_SWITCH = "switch"
PLATFORM_COVER = "cover"
PLATFORM_BUTTON = "button"

ENTITY_PLATFORMS = [
    PLATFORM_SENSOR,
    PLATFORM_BINARY_SENSOR,
    PLATFORM_SWITCH,
    PLATFORM_COVER,
    PLATFORM_BUTTON,
]

# Debug attributes
ATTR_RAW_RESPONSE = "raw_response"
ATTR_RAW_STDOUT = "raw_stdout"
ATTR_RAW_STDERR = "raw_stderr"
ATTR_EXIT_CODE = "exit_code"
ATTR_STATUS_CODE = "status_code"
ATTR_RESPONSE_HEADERS = "response_headers"
ATTR_LAST_ERROR = "last_error"
ATTR_LAST_UPDATE = "last_update"
ATTR_DEBUG_MODE = "debug_mode"
ATTR_SOURCE = "source"

# Signals / events
SIGNAL_ENTITY_UPDATED = f"{DOMAIN}_entity_updated"

# Limits
MAX_COMMAND_TIMEOUT = 60
MAX_SCAN_INTERVAL = 86400
MIN_SCAN_INTERVAL = 5
