"""Central controller for Smart Garage - pulse-counting state machine."""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import math
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from homeassistant.const import (
    STATE_HOME,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.sun import is_up as sun_is_up
from homeassistant.util import dt as dt_util

from .const import (
    CONF_ACTOR_UNREACHABLE_GRACE_S,
    CONF_AH_DIFF_THRESHOLD,
    CONF_CLOSED_SENSOR,
    CONF_CLOSED_SENSOR_INVERT,
    CONF_CONTROL_SWITCH,
    CONF_ENABLE_VENTILATION,
    CONF_EXTERNAL_BUTTON,
    CONF_HUMIDITY_THRESHOLD,
    CONF_INDOOR_HUMIDITY_SENSOR,
    CONF_INDOOR_TEMP_SENSOR,
    CONF_NAME,
    CONF_NOTIFY_HA_PLUS_PRIORITY,
    CONF_NOTIFY_HA_PLUS_SILENT,
    CONF_NOTIFY_HA_PLUS_TAG,
    CONF_NOTIFY_HA_PLUS_TARGET,
    CONF_NOTIFY_SERVICE,
    CONF_NOTIFY_TYPE,
    CONF_OPEN_SENSOR,
    CONF_OPEN_SENSOR_INVERT,
    CONF_OUTDOOR_HUMIDITY_SENSOR,
    CONF_OUTDOOR_TEMP_SENSOR,
    CONF_PRESENCE_ENTITY,
    CONF_PULSE_DELAY_S,
    CONF_PULSE_DURATION_MS,
    CONF_PULSE_TIMEOUT_S,
    CONF_RAIN_CLOSE_DELAY_MIN,
    CONF_RAIN_SENSOR,
    CONF_SAFETY_CLOSE_DELAY_S,
    CONF_SAFETY_ENABLED,
    CONF_SAFETY_VIBRATION_S,
    CONF_TRAVEL_TIME_S,
    CONF_VENTILATION_CHECK_INTERVAL,
    CONF_VENTILATION_OPEN_S,
    CONF_VENTILATION_UNTIL_OPEN,
    CONF_VIBRATION_SENSOR,
    CONF_WAIT_FOR_PULSE,
    DEFAULT_ACTOR_UNREACHABLE_GRACE_S,
    DEFAULT_AH_DIFF_THRESHOLD,
    DEFAULT_HUMIDITY_THRESHOLD,
    DEFAULT_NOTIFY_HA_PLUS_PRIORITY,
    DEFAULT_NOTIFY_HA_PLUS_SILENT,
    DEFAULT_NOTIFY_HA_PLUS_TAG,
    DEFAULT_NOTIFY_TYPE,
    DEFAULT_PULSE_DELAY_S,
    DEFAULT_PULSE_DURATION_MS,
    DEFAULT_PULSE_TIMEOUT_S,
    DEFAULT_RAIN_CLOSE_DELAY_MIN,
    DEFAULT_SAFETY_CLOSE_DELAY_S,
    DEFAULT_SAFETY_VIBRATION_S,
    DEFAULT_TRAVEL_TIME_S,
    DEFAULT_VENTILATION_CHECK_INTERVAL,
    DEFAULT_VENTILATION_OPEN_S,
    DEFAULT_VENTILATION_UNTIL_OPEN,
    DEFAULT_WAIT_FOR_PULSE,
    DOMAIN,
    DOOR_CLOSED,
    DOOR_CLOSING,
    DOOR_OPEN,
    DOOR_OPENING,
    DOOR_STOPPED_DOWN,
    DOOR_STOPPED_UP,
    DOOR_VENTILATING,
    EVENT_NOTIFICATION,
    NOTIFY_TYPE_HA_PLUS,
    NOTIFY_TYPE_NOTIFY,
    VENT_AH_HYSTERESIS_MIN,
    VENT_AH_HYSTERESIS_RATIO,
    VENT_AUTO_CLOSES_NEXT,
    VENT_AUTO_DOOR_NOT_CLOSED,
    VENT_AUTO_NIGHT,
    VENT_AUTO_NO_DATA,
    VENT_AUTO_NOT_HOME,
    VENT_AUTO_NOT_RECOMMENDED,
    VENT_AUTO_OFF,
    VENT_AUTO_OPENS_NEXT,
    VENT_AUTO_RAINING,
    VENT_AUTO_VENTILATING,
    VENT_CLIMATE_SETTLE_S,
    VENT_HUMIDITY_HYSTERESIS,
    VENT_NEUTRAL,
    VENT_NOT_RECOMMEND,
    VENT_RECOMMEND,
    VENTILATION_MIN_GAP_S,
    VENTILATION_SENSOR_TIMEOUT_S,
)

_LOGGER = logging.getLogger(__name__)
_CYCLE_FROM_CLOSED = [DOOR_OPENING, DOOR_STOPPED_UP, DOOR_CLOSING, DOOR_STOPPED_DOWN]
_CYCLE_FROM_OPEN = [DOOR_CLOSING, DOOR_STOPPED_DOWN, DOOR_OPENING, DOOR_STOPPED_UP]


def _get_manifest_version() -> str:
    """Read the current version from manifest.json (kept in sync by CI releases)."""
    manifest_path = Path(__file__).parent / "manifest.json"
    try:
        with open(manifest_path, encoding="utf-8") as f:
            return json.load(f).get("version", "unknown")
    except (OSError, json.JSONDecodeError):
        return "unknown"


_INTEGRATION_VERSION = _get_manifest_version()


def absolute_humidity(temp_c: float, rel_hum: float) -> float | None:
    """Calculate absolute humidity in g/m3 via the Magnus formula."""
    if not (0 <= rel_hum <= 100):
        return None
    try:
        es = 6.112 * math.exp((17.67 * temp_c) / (temp_c + 243.5))
        return round((es * rel_hum * 2.1674) / (273.15 + temp_c), 2)
    except (ValueError, ZeroDivisionError, OverflowError):
        return None


def dew_point(temp_c: float, rel_hum: float) -> float | None:
    """Calculate dew point in degrees C via the Magnus formula."""
    if not (0 < rel_hum <= 100):
        return None
    try:
        alpha = (17.67 * temp_c) / (243.5 + temp_c) + math.log(rel_hum / 100)
        return round((243.5 * alpha) / (17.67 - alpha), 1)
    except (ValueError, ZeroDivisionError, OverflowError):
        return None


def _safe_float(hass: HomeAssistant, eid: str | None) -> float | None:
    """Safely read an entity state as float."""
    if eid is None:
        return None
    state = hass.states.get(eid)
    if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        return None
    try:
        return float(state.state)
    except (ValueError, TypeError):
        return None


class SmartGarageController:
    """Central controller with pulse-counting state machine."""

    def __init__(self, hass: HomeAssistant, entry_id: str, config: dict[str, Any]) -> None:
        """Initialize the controller."""
        self.hass = hass
        self.entry_id = entry_id
        self._config = config

        self.control_switch: str = config[CONF_CONTROL_SWITCH]
        self.pulse_ms = int(config.get(CONF_PULSE_DURATION_MS, DEFAULT_PULSE_DURATION_MS))
        self.pulse_delay = float(config.get(CONF_PULSE_DELAY_S, DEFAULT_PULSE_DELAY_S))
        self.wait_for_pulse = bool(config.get(CONF_WAIT_FOR_PULSE, DEFAULT_WAIT_FOR_PULSE))
        self.pulse_timeout = float(config.get(CONF_PULSE_TIMEOUT_S, DEFAULT_PULSE_TIMEOUT_S))
        self.travel_time = int(config.get(CONF_TRAVEL_TIME_S, DEFAULT_TRAVEL_TIME_S))
        self.vent_open_s = float(config.get(CONF_VENTILATION_OPEN_S, DEFAULT_VENTILATION_OPEN_S))
        self.vent_until_open = bool(config.get(CONF_VENTILATION_UNTIL_OPEN, DEFAULT_VENTILATION_UNTIL_OPEN))

        self.closed_sensor: str | None = config.get(CONF_CLOSED_SENSOR)
        self.open_sensor: str | None = config.get(CONF_OPEN_SENSOR)
        self.closed_invert: bool = config.get(CONF_CLOSED_SENSOR_INVERT, False)
        self.open_invert: bool = config.get(CONF_OPEN_SENSOR_INVERT, False)
        self.vibration_sensor: str | None = config.get(CONF_VIBRATION_SENSOR)
        self.external_button: str | None = config.get(CONF_EXTERNAL_BUTTON)

        self.safety_enabled: bool = config.get(CONF_SAFETY_ENABLED, False)
        self.safety_vibration_s = int(config.get(CONF_SAFETY_VIBRATION_S, DEFAULT_SAFETY_VIBRATION_S))
        self.safety_close_delay = int(config.get(CONF_SAFETY_CLOSE_DELAY_S, DEFAULT_SAFETY_CLOSE_DELAY_S))
        self.notify_service: str = config.get(CONF_NOTIFY_SERVICE, "")
        self.notify_type: str = config.get(CONF_NOTIFY_TYPE, DEFAULT_NOTIFY_TYPE)
        self.notify_ha_plus_target: list[str] = config.get(CONF_NOTIFY_HA_PLUS_TARGET, [])
        self.notify_ha_plus_silent: bool = config.get(CONF_NOTIFY_HA_PLUS_SILENT, DEFAULT_NOTIFY_HA_PLUS_SILENT)
        self.notify_ha_plus_priority: str = config.get(
            CONF_NOTIFY_HA_PLUS_PRIORITY, DEFAULT_NOTIFY_HA_PLUS_PRIORITY
        )
        self.notify_ha_plus_tag: str = config.get(CONF_NOTIFY_HA_PLUS_TAG, DEFAULT_NOTIFY_HA_PLUS_TAG)

        self.vent_enabled_cfg: bool = config.get(CONF_ENABLE_VENTILATION, False)
        self.indoor_temp_id: str | None = config.get(CONF_INDOOR_TEMP_SENSOR)
        self.indoor_hum_id: str | None = config.get(CONF_INDOOR_HUMIDITY_SENSOR)
        self.outdoor_temp_id: str | None = config.get(CONF_OUTDOOR_TEMP_SENSOR)
        self.outdoor_hum_id: str | None = config.get(CONF_OUTDOOR_HUMIDITY_SENSOR)
        self.rain_sensor_id: str | None = config.get(CONF_RAIN_SENSOR)
        self.hum_threshold = float(config.get(CONF_HUMIDITY_THRESHOLD, DEFAULT_HUMIDITY_THRESHOLD))
        self.ah_diff_threshold = float(config.get(CONF_AH_DIFF_THRESHOLD, DEFAULT_AH_DIFF_THRESHOLD))
        self.check_interval = int(config.get(CONF_VENTILATION_CHECK_INTERVAL, DEFAULT_VENTILATION_CHECK_INTERVAL))
        self.presence_entity: str | None = config.get(CONF_PRESENCE_ENTITY)
        self.rain_close_delay = int(config.get(CONF_RAIN_CLOSE_DELAY_MIN, DEFAULT_RAIN_CLOSE_DELAY_MIN))

        # Check if humidity sensors are fully configured
        self.humidity_configured = all(
            [
                self.indoor_temp_id,
                self.indoor_hum_id,
                self.outdoor_temp_id,
                self.outdoor_hum_id,
            ]
        )
        self.rain_configured = bool(self.rain_sensor_id)

        # Pulse-counting state machine
        self._sync_state: str = DOOR_CLOSED
        self._pulse_count: int = 0
        self.position: int = 0
        self.is_ventilating: bool = False
        self.last_command: str = ""
        self.last_drive: str = DOOR_CLOSED

        self.is_pulsing: bool = False
        self._pulse_lock = asyncio.Lock()
        self._command_lock = asyncio.Lock()
        self._last_pulse_time: datetime | None = None
        self._move_start: datetime | None = None
        self._last_opened_at: datetime | None = None
        self._safety_pending: bool = False
        self._command_seq: int = 0
        self._move_start_position: int = 0
        self._explicit_full_open: bool = False
        # True from the start of a ventilation opening until the closed
        # sensor has reported "not closed" or the door is driven down again.
        # With a small gap the sensor may never leave its active range, so
        # until then an active closed sensor does not mean "door closed".
        self._vent_gap_unconfirmed: bool = False
        # True from the start pulse to the stop pulse of a ventilation opening.
        # A bouncing closed sensor must not sync to CLOSED while the door moves.
        self._vent_opening: bool = False
        self._vent_abort = asyncio.Event()
        self._vent_sensor_event = asyncio.Event()

        # Ventilation
        self.ah_indoor: float | None = None
        self.ah_outdoor: float | None = None
        self.ah_diff: float | None = None
        self.dp_indoor: float | None = None
        self.dp_outdoor: float | None = None
        self.is_raining: bool = False
        self.vent_recommendation: str = VENT_NOT_RECOMMEND
        self.vent_last_check: datetime | None = None
        self.vent_last_check_status: str | None = None
        self.vent_next_check: datetime | None = None

        # Switch states (set by switch entities via RestoreEntity)
        self.sw_ventilation_auto: bool = False
        self.sw_rain_auto_close: bool = False
        self.sw_manual_ventilation: bool = False

        self.actor_reachable: bool = True
        self.actor_unreachable_grace_s = float(
            config.get(CONF_ACTOR_UNREACHABLE_GRACE_S, DEFAULT_ACTOR_UNREACHABLE_GRACE_S)
        )
        self._actor_unreachable_unsub = None
        self._unsub: list = []
        self._travel_unsub = None
        self._rain_close_unsub = None
        self._safety_close_unsub = None
        self._climate_settle_unsub = None
        self._update_callbacks: list = []

    # -- Device info ------------------------------------------------

    @property
    def device_info(self):
        """Return device info shared by all entities."""
        from homeassistant.helpers.entity import DeviceInfo

        return DeviceInfo(
            identifiers={(DOMAIN, self.entry_id)},
            name=self._config.get(CONF_NAME, "Smart Garage"),
            manufacturer="Smart Garage",
            model="Impulse Garage Door",
            sw_version=_INTEGRATION_VERSION,
        )

    # -- Derived door state -------------------------------------------

    @property
    def door_state(self) -> str:
        """Derive current door state from sync point + pulse count."""
        if self._pulse_count == 0:
            return self._sync_state
        cycle = _CYCLE_FROM_CLOSED if self._sync_state == DOOR_CLOSED else _CYCLE_FROM_OPEN
        return cycle[(self._pulse_count - 1) % 4]

    # -- State persistence --------------------------------------------

    def get_restore_data(self) -> dict[str, Any]:
        """Return data to persist across restarts."""
        return {
            "sync_state": self._sync_state,
            "pulse_count": self._pulse_count,
            "position": self.position,
            "is_ventilating": self.is_ventilating,
            "last_command": self.last_command,
            "last_drive": self.last_drive,
        }

    def restore_state(self, data: dict[str, Any]) -> None:
        """Restore persisted state."""
        if not data:
            return
        self._sync_state = data.get("sync_state", DOOR_CLOSED)
        self._pulse_count = data.get("pulse_count", 0)
        self.position = data.get("position", 0)
        self.is_ventilating = data.get("is_ventilating", False)
        self.last_command = data.get("last_command", "")
        self.last_drive = data.get("last_drive", DOOR_CLOSED)
        _LOGGER.info(
            "Smart Garage: Restored sync=%s pulses=%d pos=%d",
            self._sync_state,
            self._pulse_count,
            self.position,
        )

    # -- Callbacks ----------------------------------------------------

    def register_update_callback(self, cb) -> None:
        """Register a callback to be invoked on state updates."""
        self._update_callbacks.append(cb)

    def unregister_update_callback(self, cb) -> None:
        """Unregister a previously registered callback."""
        if cb in self._update_callbacks:
            self._update_callbacks.remove(cb)

    def _notify_update(self) -> None:
        """Notify all registered callbacks of a state change."""
        self.last_drive = self.door_state
        for cb in self._update_callbacks:
            cb()

    # -- Lifecycle ------------------------------------------------------

    async def async_start(self) -> None:
        """Start listening to sensors and periodic checks."""
        tracked = [self.control_switch]
        for sensor in (
            self.closed_sensor,
            self.open_sensor,
            self.vibration_sensor,
            self.rain_sensor_id,
        ):
            if sensor:
                tracked.append(sensor)

        vent_sensors = []
        if self.vent_enabled_cfg and self.humidity_configured:
            for sensor in (
                self.indoor_temp_id,
                self.indoor_hum_id,
                self.outdoor_temp_id,
                self.outdoor_hum_id,
            ):
                if sensor:
                    vent_sensors.append(sensor)

        self._unsub.append(async_track_state_change_event(self.hass, tracked + vent_sensors, self._async_state_changed))
        if self.external_button:
            self._unsub.append(
                async_track_state_change_event(self.hass, [self.external_button], self._async_external_button)
            )
        if self.vent_enabled_cfg and self.humidity_configured:
            self._unsub.append(
                async_track_time_interval(
                    self.hass,
                    self._async_periodic_vent_check,
                    timedelta(minutes=self.check_interval),
                )
            )
            self.vent_next_check = dt_util.utcnow() + timedelta(minutes=self.check_interval)
            if self.presence_entity:
                self._unsub.append(
                    async_track_state_change_event(self.hass, [self.presence_entity], self._async_presence_changed)
                )

        self._sync_from_sensors()
        if self.vent_enabled_cfg and self.humidity_configured:
            self._evaluate_ventilation()

    async def async_unload(self) -> None:
        """Stop all listeners and cancel pending timers."""
        for unsub in self._unsub:
            unsub()
        self._unsub.clear()
        for handle in (
            self._travel_unsub,
            self._rain_close_unsub,
            self._safety_close_unsub,
            self._actor_unreachable_unsub,
            self._climate_settle_unsub,
        ):
            if handle:
                handle()
        self._travel_unsub = None
        self._rain_close_unsub = None
        self._safety_close_unsub = None
        self._actor_unreachable_unsub = None
        self._climate_settle_unsub = None

    # -- Sensor helpers -------------------------------------------------

    def _sensor_active(self, eid: str, invert: bool) -> bool:
        """Return True if the sensor is in the 'active' state."""
        state = self.hass.states.get(eid)
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return False
        is_on = state.state == STATE_ON
        return (not is_on) if invert else is_on

    def _sync_from_sensors(self) -> None:
        """Hard-sync state from limit switches."""
        closed = self.closed_sensor and self._sensor_active(self.closed_sensor, self.closed_invert)
        opened = self.open_sensor and self._sensor_active(self.open_sensor, self.open_invert)
        if closed and not opened:
            self._do_sync(DOOR_CLOSED, 0)
        elif opened and not closed:
            self._do_sync(DOOR_OPEN, 100)
        elif closed and opened:
            _LOGGER.warning("Smart Garage: Both position sensors active - defaulting to CLOSED")
            self._do_sync(DOOR_CLOSED, 0)

    def _do_sync(self, state: str, position: int) -> None:
        """Sync point confirmed by a limit switch. Resets pulse counter."""
        old = self.door_state
        self._sync_state = state
        self._pulse_count = 0
        self._vent_gap_unconfirmed = False
        self.position = position
        self._move_start = None
        if state == DOOR_CLOSED:
            self.is_ventilating = False
            self._safety_pending = False
        self.last_drive = state
        _LOGGER.info("Smart Garage: SYNC %s -> %s (pos=%d)", old, state, position)

    # -- Pulse counting -----------------------------------------------

    def _advance_pulse(self) -> str:
        """Count one pulse and return the new door state."""
        self._pulse_count += 1
        new_state = self.door_state
        _LOGGER.debug(
            "Smart Garage: Pulse #%d sync=%s -> %s",
            self._pulse_count,
            self._sync_state,
            new_state,
        )
        if new_state == DOOR_CLOSING:
            # Heading down: an active closed sensor is meaningful again.
            self._vent_gap_unconfirmed = False
        if new_state in (DOOR_OPENING, DOOR_CLOSING):
            # Capture the position we are moving FROM, so a brief
            # multi-pulse reversal doesn't reset the baseline to 0/100.
            self._move_start_position = self.position
            self._move_start = dt_util.utcnow()
        else:
            self._estimate_position()
            self._move_start = None
        if new_state in (DOOR_OPENING, DOOR_OPEN):
            self._last_opened_at = dt_util.utcnow()
        self.last_drive = new_state
        return new_state

    def _estimate_position(self) -> None:
        """Estimate position based on elapsed travel time from the baseline."""
        if self._move_start is None:
            return
        elapsed = (dt_util.utcnow() - self._move_start).total_seconds()
        delta = (elapsed / self.travel_time) * 100
        state = self.door_state
        if state in (DOOR_OPENING, DOOR_STOPPED_UP, DOOR_VENTILATING):
            self.position = min(max(int(self._move_start_position + delta), 1), 100)
        elif state in (DOOR_CLOSING, DOOR_STOPPED_DOWN):
            self.position = max(int(self._move_start_position - delta), 1)

    def get_live_position(self) -> int:
        """Calculate dynamic position during movement from the baseline."""
        if self.door_state in (DOOR_OPENING, DOOR_CLOSING) and self._move_start:
            elapsed = (dt_util.utcnow() - self._move_start).total_seconds()
            delta = (elapsed / self.travel_time) * 100
            if self.door_state == DOOR_OPENING:
                return min(max(int(self._move_start_position + delta), 1), 100)
            return max(int(self._move_start_position - delta), 0)
        return self.position

    # -- Pulse control --------------------------------------------------

    async def _call_control(self, domain: str, service: str) -> None:
        """Call a service on the control switch.

        Without ``wait_for_pulse`` the call is only queued. With it, we wait
        until the actor's integration has executed the command, so errors
        surface here. The timeout keeps an unresponsive actor from holding
        the command lock (and thereby blocking a stop command) forever.
        """
        data = {"entity_id": self.control_switch}
        if not self.wait_for_pulse:
            await self.hass.services.async_call(domain, service, data)
            return
        async with asyncio.timeout(self.pulse_timeout):
            await self.hass.services.async_call(domain, service, data, blocking=True)

    async def _pulse_once(self) -> tuple[bool, bool]:
        """Send a single pulse to the control switch.

        Returns ``(sent, completed)``. ``sent`` is True once the relay was
        switched on, i.e. the door motor has seen the pulse. ``completed``
        is False if the relay could not be switched off again afterwards.
        """
        domain = self.control_switch.split(".")[0]
        sent = False
        try:
            if domain == "button":
                await self._call_control("button", "press")
                return True, True
            await self._call_control("switch", "turn_on")
            sent = True
            await asyncio.sleep(self.pulse_ms / 1000)
            await self._call_control("switch", "turn_off")
            return True, True
        except Exception:
            _LOGGER.exception("Smart Garage: Pulse failed (relay switched on: %s)", sent)
            if domain != "button":
                # Never leave the relay energised, even if turn_on was
                # reported as failed but reached the actor after all.
                try:
                    await self._call_control("switch", "turn_off")
                    return sent, True
                except Exception:
                    _LOGGER.exception("Smart Garage: Could not switch the relay off")
            return sent, False
        finally:
            # Record AFTER the pulse is fully complete so _do_pulse
            # measures the gap from END of this pulse to START of next.
            self._last_pulse_time = dt_util.utcnow()

    async def _do_pulse(self) -> bool:
        """Send one pulse and advance the state machine.

        Enforces a minimum delay of ``pulse_delay`` between any two
        consecutive pulses, regardless of whether they belong to the same
        command or to two back-to-back commands.  This prevents the
        Homematic actor (or any RF relay) from receiving pulses faster
        than it can process them.
        """
        async with self._pulse_lock:
            # Enforce minimum gap since the last pulse
            if self._last_pulse_time:
                elapsed = (dt_util.utcnow() - self._last_pulse_time).total_seconds()
                remaining = self.pulse_delay - elapsed
                if remaining > 0:
                    _LOGGER.debug(
                        "Smart Garage: Enforcing %.2fs inter-pulse gap (elapsed=%.2fs, delay=%.2fs)",
                        remaining,
                        elapsed,
                        self.pulse_delay,
                    )
                    await asyncio.sleep(remaining)
                else:
                    _LOGGER.debug(
                        "Smart Garage: Inter-pulse gap OK (elapsed=%.2fs >= delay=%.2fs)",
                        elapsed,
                        self.pulse_delay,
                    )

            self.is_pulsing = True
            sent, completed = await self._pulse_once()
            if sent:
                self._advance_pulse()
                self._notify_update()
            self.is_pulsing = False
            return sent and completed

    async def _multi_pulse(self, count: int) -> None:
        """Send multiple pulses in sequence.

        The minimum gap between pulses is enforced by ``_do_pulse``
        itself, so no additional sleep is needed here.  The command lock
        held by the caller guarantees no other command's pulses can run
        concurrently, so this always finishes exactly as intended.
        """
        for _i in range(count):
            ok = await self._do_pulse()
            if not ok:
                return

    def _start_travel_timer(self, target: str) -> None:
        """Start a travel timer.

        Normally the configured limit switch (open_sensor/closed_sensor)
        provides the definitive sync via _async_state_changed, and this
        timer only exists as a proportional fallback for the no-sensor
        case. But if a limit switch IS configured and its confirmation
        never arrives (RF glitch, door physically jammed, misconfigured
        invert flag, etc.), the door state would previously stay stuck in
        OPENING/CLOSING forever - with the corresponding cover button
        permanently disabled and no self-recovery. To guard against that,
        a much longer safety-net timer is armed even when a limit switch
        is configured; if it fires, the sensor never confirmed in time and
        we treat this as a fault: send a real stop pulse (halting the
        actor if it's genuinely still mid-travel) and notify critically so
        the door can be checked physically, instead of pretending we know
        the door reached its target.
        """
        if self._travel_unsub:
            self._travel_unsub()
            self._travel_unsub = None

        has_sensor = (target == DOOR_OPEN and self.open_sensor) or (
            target == DOOR_CLOSED and self.closed_sensor
        )
        if has_sensor:
            # Generous headroom beyond the expected travel time so this
            # never fires during a normal, merely-slow-but-fine close/open.
            secs = self.travel_time * 2 + 15
        else:
            remaining = (100 - self.position) / 100 if target == DOOR_OPEN else self.position / 100
            secs = max(remaining * self.travel_time, 1)

        @callback
        def _done(_now):
            self._travel_unsub = None
            if not has_sensor:
                if self.door_state == DOOR_OPENING:
                    self._do_sync(DOOR_OPEN, 100)
                elif self.door_state == DOOR_CLOSING:
                    self._do_sync(DOOR_CLOSED, 0)
                self._notify_update()
                return

            if self.door_state in (DOOR_OPENING, DOOR_CLOSING):
                # The sensor listener only fires on a state CHANGE. If the
                # door never actually left the target position during a
                # burst of rapid button presses, the sensor was already
                # confirming the target the whole time and no fresh edge
                # event ever arrived - even though the door really is
                # where it should be. Re-check the sensor directly before
                # assuming a real fault: acting on a stale CLOSING/OPENING
                # state here would send a real extra pulse to an impulse
                # motor, which can drive it the wrong way (e.g. open an
                # already-closed door) instead of stopping it.
                target_sensor = self.open_sensor if target == DOOR_OPEN else self.closed_sensor
                target_invert = self.open_invert if target == DOOR_OPEN else self.closed_invert
                if target_sensor and self._sensor_active(target_sensor, target_invert):
                    _LOGGER.info(
                        "Smart Garage: travel timer expired but %s sensor "
                        "already confirms target - resyncing without a "
                        "safety pulse.",
                        target,
                    )
                    self._do_sync(target, 100 if target == DOOR_OPEN else 0)
                    self._notify_update()
                    return

                _LOGGER.warning(
                    "Smart Garage: limit switch did not confirm within %.0fs "
                    "while %s - sending a stop pulse as a safety fallback.",
                    secs,
                    self.door_state,
                )
                self._fire_notification(
                    self._bi("Endschalter-Timeout", "Limit Switch Timeout"),
                    self._bi(
                        "Der erwartete Endschalter hat nicht rechtzeitig bestätigt. "
                        "Sicherheitshalber wurde ein Stopp-Impuls gesendet - bitte "
                        "Garagentor prüfen.",
                        "The expected limit switch did not confirm in time. A stop "
                        "pulse was sent as a precaution - please check the garage "
                        "door.",
                    ),
                    critical=True,
                )
                self.hass.async_create_task(self.async_stop())

        self._travel_unsub = async_call_later(self.hass, secs, _done)

    def _cancel_travel_timer(self) -> None:
        """Cancel the pending travel timer, if any."""
        if self._travel_unsub:
            self._travel_unsub()
            self._travel_unsub = None

    # -- Cover commands -------------------------------------------------

    @contextlib.asynccontextmanager
    async def _exclusive_command(self):
        """Ensure only one top-level command's pulses are ever in flight.

        A new command waits for any currently in-progress command (e.g. a
        multi-pulse reversal sequence) to finish naturally before starting.
        This guarantees pulses from two commands can never interleave and
        corrupt the pulse count, at the cost of a small delay (at most a
        couple of pulse-delay intervals) if a new command arrives while a
        multi-pulse sequence is still running.
        """
        async with self._command_lock:
            yield

    async def async_open(self) -> None:
        """Open the garage door."""
        async with self._exclusive_command():
            await self._async_open_impl()

    async def _async_open_impl(self) -> None:
        self._command_seq += 1
        # This is an explicit, user-initiated (or automation-initiated via
        # this integration's own service call) open command. It must never
        # be treated as an accidental opening, even from a ventilating state.
        self._explicit_full_open = True
        state = self.door_state
        self.last_command = "up"
        if state in (DOOR_OPEN, DOOR_OPENING):
            return
        if state in (DOOR_CLOSED, DOOR_STOPPED_DOWN):
            await self._do_pulse()
            self._start_travel_timer(DOOR_OPEN)
        elif state == DOOR_CLOSING:
            await self._multi_pulse(2)
            self._start_travel_timer(DOOR_OPEN)
        elif state in (DOOR_STOPPED_UP, DOOR_VENTILATING):
            await self._multi_pulse(3)
            self._start_travel_timer(DOOR_OPEN)

    async def async_close(self) -> None:
        """Close the garage door."""
        self._end_vent_wait()
        async with self._exclusive_command():
            await self._async_close_impl()

    async def _async_close_impl(self) -> None:
        self._command_seq += 1
        state = self.door_state
        self.last_command = "down"
        if state in (DOOR_CLOSED, DOOR_CLOSING):
            return
        if state in (DOOR_OPEN, DOOR_STOPPED_UP, DOOR_VENTILATING):
            await self._do_pulse()
            self._start_travel_timer(DOOR_CLOSED)
        elif state == DOOR_STOPPED_DOWN:
            await self._multi_pulse(3)
            self._start_travel_timer(DOOR_CLOSED)
        elif state == DOOR_OPENING:
            await self._multi_pulse(2)
            self._start_travel_timer(DOOR_CLOSED)

    async def async_stop(self) -> None:
        """Stop the garage door."""
        self._end_vent_wait()
        async with self._exclusive_command():
            await self._async_stop_impl()

    async def _async_stop_impl(self) -> None:
        self._command_seq += 1
        # Once movement is deliberately halted, any further unexpected
        # movement toward fully open should be treated as unexpected again.
        self._explicit_full_open = False
        state = self.door_state
        self.last_command = "stop"
        if state in (
            DOOR_CLOSED,
            DOOR_OPEN,
            DOOR_STOPPED_UP,
            DOOR_STOPPED_DOWN,
            DOOR_VENTILATING,
        ):
            return
        await self._do_pulse()
        self._notify_update()
        if self.door_state == state:
            # The pulse never reached the actor, so the door is still
            # moving. Keep the travel timer armed.
            return
        self._cancel_travel_timer()

    def _end_vent_wait(self) -> None:
        """Stop a running ventilation opening right away."""
        self._vent_abort.set()
        self._vent_sensor_event.set()

    async def _wait_ventilation_gap(self, by_sensor: bool) -> None:
        """Wait between the start pulse and the stop pulse.

        Normally lasts for the opening duration. With ``by_sensor`` the
        opening duration is ignored and the wait ends as soon as the closed
        sensor reports open, at the latest after the timeout. A stop or close
        command ends either wait early.
        """
        # Without a short pause the drive would see one long pulse.
        await asyncio.sleep(VENTILATION_MIN_GAP_S)
        if not by_sensor:
            with contextlib.suppress(TimeoutError):
                async with asyncio.timeout(max(self.vent_open_s - VENTILATION_MIN_GAP_S, 0)):
                    await self._vent_abort.wait()
            return
        try:
            async with asyncio.timeout(VENTILATION_SENSOR_TIMEOUT_S - VENTILATION_MIN_GAP_S):
                await self._vent_sensor_event.wait()
        except TimeoutError:
            _LOGGER.warning(
                "Smart Garage: closed sensor did not report open within %ss after the start pulse - stopping.",
                VENTILATION_SENSOR_TIMEOUT_S,
            )
            self._fire_notification(
                self._bi("Lüftung: Endschalter meldet nicht", "Ventilation: limit switch not reporting"),
                self._bi(
                    "Der untere Endschalter hat beim Lüften nicht rechtzeitig „offen“ gemeldet. "
                    "Das Tor wurde gestoppt - bitte prüfen.",
                    "The closed limit switch did not report open in time while opening for ventilation. "
                    "The door was stopped - please check it.",
                ),
                critical=True,
            )

    async def async_open_ventilation(self) -> None:
        """Open the door to ventilation position."""
        async with self._exclusive_command():
            await self._async_open_ventilation_impl()

    async def _async_open_ventilation_impl(self) -> None:
        self._command_seq += 1
        # This call intends only a small gap. Explicitly mark that we are
        # NOT expecting a full open, so the safety check stays active if
        # the door overshoots far past the ventilation gap.
        self._explicit_full_open = False
        if self.door_state != DOOR_CLOSED:
            return
        self.last_command = "ventilate"
        # Only wait for the sensor if it currently confirms "closed". If it is
        # missing or unavailable, its change could never be seen.
        by_sensor = bool(
            self.vent_until_open and self.closed_sensor and self._sensor_active(self.closed_sensor, self.closed_invert)
        )
        if by_sensor:
            _LOGGER.info("Smart Garage: Ventilation open (until the closed sensor reports open)")
        else:
            _LOGGER.info("Smart Garage: Ventilation open (%.1fs)", self.vent_open_s)
        self._vent_gap_unconfirmed = True
        self._vent_abort.clear()
        self._vent_sensor_event.clear()
        self._vent_opening = True
        try:
            await self._do_pulse()
            if self.door_state == DOOR_CLOSED:
                # The opening pulse never reached the actor. Sending the second
                # one now would start the door instead of stopping it.
                self._vent_gap_unconfirmed = False
                return
            await self._wait_ventilation_gap(by_sensor)
            if self.door_state != DOOR_OPENING:
                # Stopped by the wall button or confirmed fully open meanwhile.
                # Another pulse would start the door instead of stopping it.
                return
            # The ventilation gap IS the intended delay between these two
            # pulses. Override _last_pulse_time so the gap enforcement in
            # _do_pulse doesn't add extra waiting on top of it.
            self._last_pulse_time = dt_util.utcnow() - timedelta(seconds=self.pulse_delay)
            await self._do_pulse()
        finally:
            self._vent_opening = False
        self.is_ventilating = True
        self._notify_update()

    async def async_close_ventilation(self) -> None:
        """Close the door from ventilation position."""
        async with self._exclusive_command():
            await self._async_close_ventilation_impl()

    async def _async_close_ventilation_impl(self) -> None:
        self._command_seq += 1
        state = self.door_state
        if state not in (DOOR_STOPPED_UP, DOOR_VENTILATING):
            if state in (DOOR_OPEN, DOOR_OPENING):
                await self._async_close_impl()
            return
        self.last_command = "ventilate_close"
        await self._do_pulse()
        if self.door_state == state:
            # The pulse never reached the actor, the door is still open.
            return
        self.is_ventilating = False
        self._start_travel_timer(DOOR_CLOSED)

    # -- Manual ventilation toggle ----------------------------------------

    async def async_set_manual_ventilation(self, on: bool) -> None:
        """Toggle ventilation position manually."""
        if on:
            if self.door_state == DOOR_CLOSED:
                await self.async_open_ventilation()
        else:
            if self.is_ventilating:
                await self.async_close_ventilation()
            self.sw_manual_ventilation = False

    # -- Sensor event handling ----------------------------------------------

    @callback
    def _async_state_changed(self, event: Event) -> None:
        """Handle a tracked sensor state change."""
        eid = event.data.get("entity_id")
        new = event.data.get("new_state")
        old = event.data.get("old_state")
        if new is None:
            return

        if eid == self.control_switch:
            # We only use the control switch's own state for reachability
            # monitoring here. We deliberately do NOT try to infer external
            # button presses from its on/off echo: distinguishing "our own
            # pulse's delayed RF confirmation" from "someone else toggled
            # this switch" is inherently unreliable with radio hardware and
            # any misattribution directly corrupts the pulse-count state
            # machine. Physical button presses are already captured reliably
            # via the dedicated external_button entity, if configured.
            #
            # The Homematic actor communicates over RF and its underlying
            # client occasionally has to retry a command before getting a
            # confirmation, during which HA may briefly report this entity
            # as unavailable/unknown (a few hundred ms to a couple of
            # seconds). Treating every such blip as "actor unreachable"
            # produces false-positive critical notifications on ordinary
            # pulses. Instead, going unreachable is debounced: a timer is
            # armed for `actor_unreachable_grace_s` and the state is only
            # declared truly unreachable if it's still unavailable once
            # that timer fires. Recovery is never debounced - the moment
            # the entity reports a real state again, reachability is
            # restored immediately.
            is_available = new.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN)

            if is_available:
                if self._actor_unreachable_unsub:
                    self._actor_unreachable_unsub()
                    self._actor_unreachable_unsub = None
                if not self.actor_reachable:
                    self.actor_reachable = True
                    self._notify_update()
                return

            if self.actor_reachable and not self._actor_unreachable_unsub:

                @callback
                def _confirm_unreachable(_now):
                    self._actor_unreachable_unsub = None
                    current = self.hass.states.get(self.control_switch)
                    if current is None or current.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                        self.actor_reachable = False
                        if self.door_state != DOOR_CLOSED:
                            self._fire_notification(
                                self._bi("Aktor nicht erreichbar", "Actor unreachable"),
                                self._bi(
                                    "Das Garagentor ist offen und der Aktor ist nicht erreichbar.",
                                    "Garage door is open and actor is unreachable.",
                                ),
                                critical=True,
                            )
                        self._notify_update()

                self._actor_unreachable_unsub = async_call_later(
                    self.hass, self.actor_unreachable_grace_s, _confirm_unreachable
                )
            return

        if eid == self.closed_sensor:
            if new.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                return
            if not self._sensor_active(eid, self.closed_invert):
                self._vent_gap_unconfirmed = False
                self._vent_sensor_event.set()
            elif self._vent_gap_unconfirmed or self._vent_opening:
                _LOGGER.debug("Smart Garage: Closed sensor still active in ventilation gap - ignored")
            else:
                self._do_sync(DOOR_CLOSED, 0)
                self._cancel_travel_timer()
                self._notify_update()

        elif eid == self.open_sensor:
            if new.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                return
            if self._sensor_active(eid, self.open_invert):
                if self.is_ventilating and self.safety_enabled and not self._explicit_full_open:
                    # The door is now confirmed fully open even though we
                    # only expected the ventilation gap. Sync the
                    # pulse-counting state machine to OPEN now, so that the
                    # later safety-triggered close (_trigger_accidental_
                    # open_safety) sends the correct number of pulses for
                    # closing from fully open. Without this, the pulse
                    # count stayed at the stale ventilation-gap value and
                    # the close only sent the single pulse appropriate for
                    # the narrow gap, not for a full-open door - leaving
                    # the cover stuck without ever reaching the closed
                    # limit switch. is_ventilating is intentionally left
                    # True here; it's only cleared once DOOR_CLOSED is
                    # actually confirmed.
                    self._do_sync(DOOR_OPEN, 100)
                    self._cancel_travel_timer()
                    self._trigger_accidental_open_safety()
                else:
                    self._do_sync(DOOR_OPEN, 100)
                    self.is_ventilating = False
                    self._explicit_full_open = False
                    self._cancel_travel_timer()
                self._notify_update()

        elif eid == self.vibration_sensor:
            is_on = new.state == STATE_ON
            was_on = old and old.state == STATE_ON
            if is_on and not was_on and self.is_ventilating and self.safety_enabled and not self._explicit_full_open:
                self._schedule_vibration_safety()
            if not is_on and was_on:
                if self.closed_sensor and self._sensor_active(self.closed_sensor, self.closed_invert):
                    if not (self._vent_gap_unconfirmed or self._vent_opening):
                        self._do_sync(DOOR_CLOSED, 0)
                elif self.open_sensor and self._sensor_active(self.open_sensor, self.open_invert):
                    if not (self.is_ventilating and self.safety_enabled):
                        self._do_sync(DOOR_OPEN, 100)
                else:
                    self._estimate_position()
                self._notify_update()

        elif eid == self.rain_sensor_id:
            was_raining = self.is_raining
            self.is_raining = new.state == STATE_ON
            if self.is_raining and not was_raining:
                self._handle_rain_start()
            if self.humidity_configured:
                self._evaluate_ventilation(keep_on_missing=True)
            self._notify_update()

        elif eid in (
            self.indoor_temp_id,
            self.indoor_hum_id,
            self.outdoor_temp_id,
            self.outdoor_hum_id,
        ):
            self._schedule_climate_evaluation()

    @callback
    def _async_external_button(self, event: Event) -> None:
        """Handle a physical button press."""
        new = event.data.get("new_state")
        if new is None or self.is_pulsing:
            return
        if self._last_pulse_time and (dt_util.utcnow() - self._last_pulse_time).total_seconds() < 3.0:
            return
        _LOGGER.info("Smart Garage: External button press")
        self.last_command = "manual"
        # A physical button press is always a deliberate user action.
        self._explicit_full_open = True
        self._advance_pulse()
        state = self.door_state
        if state == DOOR_OPENING:
            self._start_travel_timer(DOOR_OPEN)
        elif state == DOOR_CLOSING:
            self._start_travel_timer(DOOR_CLOSED)
        if self.is_ventilating:
            self.is_ventilating = False
        self._notify_update()

    # -- Safety -----------------------------------------------------------

    def _schedule_vibration_safety(self) -> None:
        """Schedule a safety check after the vibration threshold elapses."""
        if self._safety_close_unsub:
            self._safety_close_unsub()

        @callback
        def _check(_now):
            self._safety_close_unsub = None
            if not self.is_ventilating or self._explicit_full_open:
                return
            if self.vibration_sensor:
                vib = self.hass.states.get(self.vibration_sensor)
                if vib and vib.state == STATE_ON:
                    self._trigger_accidental_open_safety()

        self._safety_close_unsub = async_call_later(self.hass, self.safety_vibration_s, _check)

    def _trigger_accidental_open_safety(self) -> None:
        """Handle detection of accidental opening during ventilation."""
        if self._safety_pending:
            return
        self._safety_pending = True
        self._fire_notification(
            self._bi("Versehentliches Öffnen", "Accidental opening"),
            self._bi(
                f"Tor schließt in {self.safety_close_delay}s.",
                f"Door will close in {self.safety_close_delay}s.",
            ),
            critical=True,
        )

        @callback
        def _close(_now):
            if self.door_state not in (DOOR_CLOSED, DOOR_CLOSING):
                self.hass.async_create_task(self.async_close())
            self._safety_pending = False

        async_call_later(self.hass, self.safety_close_delay, _close)

    # -- Rain ---------------------------------------------------------------

    def _handle_rain_start(self) -> None:
        """Handle rain sensor turning on."""
        if not self.sw_rain_auto_close or not self.rain_configured:
            return
        if self.door_state == DOOR_CLOSED:
            return

        if self.is_ventilating:
            self._fire_notification(
                self._bi("Regen - Lüftung schließt", "Rain - closing ventilation"),
                self._bi(
                    "Regen erkannt, Garagentor wird geschlossen.",
                    "Rain detected, closing garage door.",
                ),
            )
            self.hass.async_create_task(self.async_close_ventilation())
            return

        if self._last_opened_at is None:
            return
        elapsed = (dt_util.utcnow() - self._last_opened_at).total_seconds()
        required = self.rain_close_delay * 60

        if elapsed >= required:
            self._fire_notification(
                self._bi("Regen - Tor schließt", "Rain - closing door"),
                self._bi(
                    "Regen erkannt, Garagentor wird jetzt geschlossen.",
                    "Rain detected, closing garage door now.",
                ),
            )
            self.hass.async_create_task(self.async_close())
        else:
            remaining = required - elapsed
            self._fire_notification(
                self._bi("Regen - Tor offen", "Rain - door open"),
                self._bi(
                    f"Regen erkannt. Tor schließt in {int(remaining)}s, falls es weiter regnet.",
                    f"Rain detected. Door will close in {int(remaining)}s if still raining.",
                ),
            )
            if self._rain_close_unsub:
                self._rain_close_unsub()

            @callback
            def _delayed(_now):
                self._rain_close_unsub = None
                if not self.is_raining or self.door_state == DOOR_CLOSED or not self.sw_rain_auto_close:
                    return
                self._fire_notification(
                    self._bi("Regen - schließt jetzt", "Rain - closing now"),
                    self._bi(
                        "Es regnet weiterhin. Garagentor wird geschlossen.",
                        "Still raining. Closing garage door.",
                    ),
                )
                self.hass.async_create_task(self.async_close())

            self._rain_close_unsub = async_call_later(self.hass, remaining, _delayed)

    # -- Ventilation ----------------------------------------------------------

    def _schedule_climate_evaluation(self) -> None:
        """Evaluate shortly after a climate update, once all values are in.

        The window starts with the first update and isn't extended by later
        ones, so a chatty sensor can't postpone the evaluation forever.
        """
        if self._climate_settle_unsub:
            return

        @callback
        def _settled(_now):
            self._climate_settle_unsub = None
            self._evaluate_ventilation(keep_on_missing=True)
            self._notify_update()

        self._climate_settle_unsub = async_call_later(self.hass, VENT_CLIMATE_SETTLE_S, _settled)

    def _evaluate_ventilation(self, *, keep_on_missing: bool = False) -> None:
        """Recalculate absolute humidity, dew point, and recommendation.

        With ``keep_on_missing`` the previous values are kept while a climate
        sensor has no value, so a brief dropout doesn't make the
        recommendation flip. The periodic check doesn't use it, so a sensor
        that stays away still ends the recommendation.
        """
        if not self.vent_enabled_cfg or not self.humidity_configured:
            self.vent_recommendation = VENT_NOT_RECOMMEND
            return

        indoor_temp = _safe_float(self.hass, self.indoor_temp_id)
        indoor_hum = _safe_float(self.hass, self.indoor_hum_id)
        outdoor_temp = _safe_float(self.hass, self.outdoor_temp_id)
        outdoor_hum = _safe_float(self.hass, self.outdoor_hum_id)

        if self.rain_configured:
            rain_state = self.hass.states.get(self.rain_sensor_id)
            self.is_raining = rain_state is not None and rain_state.state == STATE_ON

        if (
            keep_on_missing
            and not self.is_raining
            and any(v is None for v in (indoor_temp, indoor_hum, outdoor_temp, outdoor_hum))
        ):
            return

        self.ah_indoor = (
            absolute_humidity(indoor_temp, indoor_hum) if indoor_temp is not None and indoor_hum is not None else None
        )
        self.dp_indoor = (
            dew_point(indoor_temp, indoor_hum) if indoor_temp is not None and indoor_hum is not None else None
        )
        self.ah_outdoor = (
            absolute_humidity(outdoor_temp, outdoor_hum)
            if outdoor_temp is not None and outdoor_hum is not None
            else None
        )
        self.dp_outdoor = (
            dew_point(outdoor_temp, outdoor_hum) if outdoor_temp is not None and outdoor_hum is not None else None
        )
        self.ah_diff = (
            round(self.ah_indoor - self.ah_outdoor, 2)
            if self.ah_indoor is not None and self.ah_outdoor is not None
            else None
        )

        if any(v is None for v in (self.ah_indoor, self.ah_outdoor, indoor_hum)) or self.is_raining:
            self.vent_recommendation = VENT_NOT_RECOMMEND
            return
        if self.ah_outdoor >= self.ah_indoor:
            self.vent_recommendation = VENT_NOT_RECOMMEND
            return
        # Hysteresis: a level is reached at its threshold, but only left again
        # once the value has dropped clearly below it. Otherwise sensor noise
        # around a threshold makes the recommendation flicker.
        ah_margin = max(VENT_AH_HYSTERESIS_MIN, self.ah_diff_threshold * VENT_AH_HYSTERESIS_RATIO)
        previous = self.vent_recommendation
        keep_recommend = previous == VENT_RECOMMEND
        keep_neutral = previous in (VENT_RECOMMEND, VENT_NEUTRAL)
        recommend_ah = self.ah_diff_threshold - (ah_margin if keep_recommend else 0)
        recommend_hum = self.hum_threshold - (VENT_HUMIDITY_HYSTERESIS if keep_recommend else 0)
        neutral_ah = self.ah_diff_threshold * 0.5 - (ah_margin if keep_neutral else 0)
        if self.ah_diff >= recommend_ah and indoor_hum >= recommend_hum:
            self.vent_recommendation = VENT_RECOMMEND
        elif self.ah_diff >= neutral_ah:
            self.vent_recommendation = VENT_NEUTRAL
        else:
            self.vent_recommendation = VENT_NOT_RECOMMEND

    @callback
    def _async_presence_changed(self, _event: Event) -> None:
        """Refresh the automation status. The door only reacts at the next check."""
        self._notify_update()

    @property
    def vent_auto_status(self) -> str:
        """What the automatic ventilation does at the next check, or why not.

        The periodic check acts on this value, so what the diagnostic sensor
        shows can't differ from what the automation does.
        """
        if not self.sw_ventilation_auto:
            return VENT_AUTO_OFF

        blocked: str | None = None
        presence = self.hass.states.get(self.presence_entity) if self.presence_entity else None
        if presence and presence.state not in (STATE_HOME, STATE_ON, "Anwesend"):
            blocked = VENT_AUTO_NOT_HOME
        elif not sun_is_up(self.hass):
            blocked = VENT_AUTO_NIGHT

        if self.is_ventilating:
            if blocked or self.vent_recommendation == VENT_NOT_RECOMMEND:
                return VENT_AUTO_CLOSES_NEXT
            return VENT_AUTO_VENTILATING
        if blocked:
            return blocked
        if self.vent_recommendation != VENT_RECOMMEND:
            if self.is_raining:
                return VENT_AUTO_RAINING
            if self.ah_diff is None:
                return VENT_AUTO_NO_DATA
            return VENT_AUTO_NOT_RECOMMENDED
        if self.door_state != DOOR_CLOSED:
            return VENT_AUTO_DOOR_NOT_CLOSED
        return VENT_AUTO_OPENS_NEXT

    @property
    def vent_auto_details(self) -> dict[str, Any]:
        """Return the inputs behind ``vent_auto_status``."""
        presence = self.hass.states.get(self.presence_entity) if self.presence_entity else None
        return {
            "recommendation": self.vent_recommendation,
            "ah_diff": self.ah_diff,
            "ah_diff_threshold": self.ah_diff_threshold,
            "indoor_humidity": _safe_float(self.hass, self.indoor_hum_id),
            "humidity_threshold": self.hum_threshold,
            "is_raining": self.is_raining,
            "sun_is_up": sun_is_up(self.hass),
            "presence_entity": self.presence_entity,
            "presence_state": presence.state if presence else None,
            "door_state": self.door_state,
            "last_check": self.vent_last_check.isoformat() if self.vent_last_check else None,
            "last_check_status": self.vent_last_check_status,
            "next_check": self.vent_next_check.isoformat() if self.vent_next_check else None,
        }

    @callback
    def _async_periodic_vent_check(self, _now) -> None:
        """Periodic re-evaluation with optional auto-control."""
        if not self._climate_settle_unsub:
            # Otherwise new values are still arriving: act on the last
            # complete evaluation instead of a mix of old and new values.
            self._evaluate_ventilation()
        status = self.vent_auto_status
        self.vent_last_check = dt_util.utcnow()
        self.vent_last_check_status = status
        self.vent_next_check = self.vent_last_check + timedelta(minutes=self.check_interval)
        self._notify_update()
        _LOGGER.debug("Smart Garage: Auto ventilation check: %s %s", status, self.vent_auto_details)
        if status == VENT_AUTO_OPENS_NEXT:
            self.hass.async_create_task(self.async_open_ventilation())
        elif status == VENT_AUTO_CLOSES_NEXT:
            self.hass.async_create_task(self.async_close_ventilation())

    # -- Notifications ----------------------------------------------------------

    @staticmethod
    def _bi(de: str, en: str) -> str:
        """Combine a German and English string into one bilingual notification string.

        Matches the project's existing bilingual convention (README/CHANGELOG:
        German text, then " / ", then the English equivalent) so notifications
        read the same way regardless of which family member's phone shows them.
        """
        return f"{de} / {en}"

    def _fire_notification(self, title: str, message: str, critical: bool = False) -> None:
        """Fire a notification event and dispatch via the configured channel."""
        _LOGGER.info("Smart Garage: %s - %s", title, message)
        self.hass.bus.async_fire(
            EVENT_NOTIFICATION,
            {"title": title, "message": message, "critical": critical},
        )

        if self.notify_type == NOTIFY_TYPE_NOTIFY and self.notify_service:
            parts = self.notify_service.split(".", 1)
            if len(parts) == 2:
                self.hass.async_create_task(
                    self.hass.services.async_call(parts[0], parts[1], {"title": title, "message": message})
                )
            return

        if self.notify_type == NOTIFY_TYPE_HA_PLUS and self.notify_ha_plus_target:
            self.hass.async_create_task(
                self.hass.services.async_call(
                    "notify_ha_plus",
                    "send_notification",
                    {
                        "target": self.notify_ha_plus_target,
                        "title": title,
                        "message": message,
                        "critical": critical,
                        "silent": self.notify_ha_plus_silent,
                        "priority": self.notify_ha_plus_priority,
                        "tag": self.notify_ha_plus_tag,
                    },
                )
            )
            return

        self.hass.async_create_task(
            self.hass.services.async_call(
                "persistent_notification",
                "create",
                {"title": title, "message": message},
            )
        )
