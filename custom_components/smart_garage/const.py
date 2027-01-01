"""Constants for the Smart Garage integration v1.0."""
DOMAIN = "smart_garage"

# Config keys
CONF_NAME = "name"
CONF_CONTROL_SWITCH = "control_switch"
CONF_PULSE_DURATION_MS = "pulse_duration_ms"
CONF_PULSE_DELAY_S = "pulse_delay_s"
CONF_WAIT_FOR_PULSE = "wait_for_pulse"
CONF_PULSE_TIMEOUT_S = "pulse_timeout_s"
CONF_CLOSED_SENSOR = "closed_sensor"
CONF_OPEN_SENSOR = "open_sensor"
CONF_CLOSED_SENSOR_INVERT = "closed_sensor_invert"
CONF_OPEN_SENSOR_INVERT = "open_sensor_invert"
CONF_VIBRATION_SENSOR = "vibration_sensor"
CONF_TRAVEL_TIME_S = "travel_time_s"
CONF_EXTERNAL_BUTTON = "external_button"
CONF_SAFETY_ENABLED = "safety_enabled"
CONF_SAFETY_VIBRATION_S = "safety_vibration_s"
CONF_SAFETY_CLOSE_DELAY_S = "safety_close_delay_s"
CONF_NOTIFY_SERVICE = "notify_service"
CONF_NOTIFY_TYPE = "notify_type"
CONF_NOTIFY_HA_PLUS_TARGET = "notify_ha_plus_target"
CONF_NOTIFY_HA_PLUS_SILENT = "notify_ha_plus_silent"
CONF_NOTIFY_HA_PLUS_PRIORITY = "notify_ha_plus_priority"
CONF_NOTIFY_HA_PLUS_TAG = "notify_ha_plus_tag"
CONF_ACTOR_UNREACHABLE_GRACE_S = "actor_unreachable_grace_s"
CONF_ENABLE_VENTILATION = "enable_ventilation"
CONF_INDOOR_TEMP_SENSOR = "indoor_temp_sensor"
CONF_INDOOR_HUMIDITY_SENSOR = "indoor_humidity_sensor"
CONF_OUTDOOR_TEMP_SENSOR = "outdoor_temp_sensor"
CONF_OUTDOOR_HUMIDITY_SENSOR = "outdoor_humidity_sensor"
CONF_RAIN_SENSOR = "rain_sensor"
CONF_HUMIDITY_THRESHOLD = "humidity_threshold"
CONF_AH_DIFF_THRESHOLD = "ah_diff_threshold"
CONF_VENTILATION_OPEN_S = "ventilation_open_s"
CONF_VENTILATION_UNTIL_OPEN = "ventilation_until_open"
CONF_VENTILATION_CHECK_INTERVAL = "ventilation_check_interval"
CONF_PRESENCE_ENTITY = "presence_entity"
CONF_RAIN_CLOSE_DELAY_MIN = "rain_close_delay_min"

# Defaults
DEFAULT_PULSE_DURATION_MS = 300
DEFAULT_PULSE_DELAY_S = 1.0
DEFAULT_WAIT_FOR_PULSE = False
DEFAULT_PULSE_TIMEOUT_S = 5
DEFAULT_TRAVEL_TIME_S = 20
DEFAULT_SAFETY_VIBRATION_S = 7
DEFAULT_SAFETY_CLOSE_DELAY_S = 10
DEFAULT_HUMIDITY_THRESHOLD = 55
DEFAULT_AH_DIFF_THRESHOLD = 5.0
DEFAULT_VENTILATION_OPEN_S = 1.0
DEFAULT_VENTILATION_UNTIL_OPEN = False
# When opening until the closed sensor reports open, stop at the latest this
# long after the start pulse. Always keep the minimum pause after the start
# pulse so the drive sees two separate pulses.
VENTILATION_SENSOR_TIMEOUT_S = 5
VENTILATION_MIN_GAP_S = 0.1
DEFAULT_VENTILATION_CHECK_INTERVAL = 15
DEFAULT_RAIN_CLOSE_DELAY_MIN = 4
NOTIFY_TYPE_NONE = "none"
NOTIFY_TYPE_NOTIFY = "notify"
NOTIFY_TYPE_HA_PLUS = "notify_ha_plus"
DEFAULT_NOTIFY_TYPE = NOTIFY_TYPE_NONE
DEFAULT_NOTIFY_HA_PLUS_SILENT = False
DEFAULT_NOTIFY_HA_PLUS_PRIORITY = "high"
DEFAULT_NOTIFY_HA_PLUS_TAG = "smart_garage"
DEFAULT_ACTOR_UNREACHABLE_GRACE_S = 5

# Door states
DOOR_CLOSED = "closed"
DOOR_OPENING = "opening"
DOOR_OPEN = "open"
DOOR_CLOSING = "closing"
DOOR_STOPPED_UP = "stopped_up"
DOOR_STOPPED_DOWN = "stopped_down"
DOOR_VENTILATING = "ventilating"

# Ventilation recommendation
VENT_RECOMMEND = "recommend"
VENT_NEUTRAL = "neutral"
VENT_NOT_RECOMMEND = "not_recommend"
# How far a value must drop below its threshold before the recommendation
# falls back (share of the AH threshold, at least MIN g/m3, and % humidity)
VENT_AH_HYSTERESIS_RATIO = 0.1
VENT_AH_HYSTERESIS_MIN = 0.2
VENT_HUMIDITY_HYSTERESIS = 2
# Temperature and humidity arrive as separate updates. Wait this long after
# the first one, so they are not evaluated as a mix of old and new values.
VENT_CLIMATE_SETTLE_S = 5

# What the automatic ventilation is doing, or why it isn't doing anything
VENT_AUTO_OFF = "off"
VENT_AUTO_NOT_HOME = "not_home"
VENT_AUTO_NIGHT = "night"
VENT_AUTO_NO_DATA = "no_data"
VENT_AUTO_RAINING = "raining"
VENT_AUTO_NOT_RECOMMENDED = "not_recommended"
VENT_AUTO_DOOR_NOT_CLOSED = "door_not_closed"
VENT_AUTO_OPENS_NEXT = "opens_at_next_check"
VENT_AUTO_VENTILATING = "ventilating"
VENT_AUTO_CLOSES_NEXT = "closes_at_next_check"
VENT_AUTO_STATES = [
    VENT_AUTO_OFF,
    VENT_AUTO_NOT_HOME,
    VENT_AUTO_NIGHT,
    VENT_AUTO_NO_DATA,
    VENT_AUTO_RAINING,
    VENT_AUTO_NOT_RECOMMENDED,
    VENT_AUTO_DOOR_NOT_CLOSED,
    VENT_AUTO_OPENS_NEXT,
    VENT_AUTO_VENTILATING,
    VENT_AUTO_CLOSES_NEXT,
]

EVENT_NOTIFICATION = f"{DOMAIN}_notification"
PLATFORMS = ["cover", "sensor", "switch", "binary_sensor"]
