"""Polls the gateway, the pump station and the camera, applies the alarm rule, keeps UI state."""

from collections import deque
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from .commands import (
    Command,
    InjectSurge,
    SetDioMode,
    SetDioOutput,
    SetLed,
    SetPumpRunning,
    SetThreshold,
)
from .hardware.dio import CHANNELS, DigitalIo, Mode
from .hardware.leds import Color, Leds
from .hardware.system import SystemMonitor, SystemStatus
from .machine import PumpReading, PumpStation
from .vision import VisionReading, VisionSource

ALARM_LED = 4
ALARM_OUTPUT = 1
DEFAULT_THRESHOLD_BAR = 7.5
TREND_SAMPLES = 60
MAX_EVENTS = 50

DIO_LABELS = {1: "Alarm beacon", 2: "Door switch", 3: "Emergency stop"}


@dataclass(frozen=True)
class Event:
    time: datetime
    level: str  # "info", "ok", "warn" or "danger"
    text: str


class Engine:
    def __init__(
        self,
        *,
        version: str,
        leds: Leds,
        dio: DigitalIo,
        system: SystemMonitor,
        pump: PumpStation,
        vision: VisionSource | None = None,
    ) -> None:
        self._version = version
        self._leds = leds
        self._dio = dio
        self._system = system
        self._pump = pump
        self._vision = vision
        self._vision_reading: VisionReading | None = None

        self._status: SystemStatus = system.read()
        self._reading: PumpReading | None = None
        self._threshold_bar = DEFAULT_THRESHOLD_BAR
        self._alarm = False
        # What the user chose for the alarm LED and output; applied while nothing is wrong.
        self._idle_led_color = Color.OFF
        self._idle_output_closed = False

        self._temp_trend: deque[float] = deque(maxlen=TREND_SAMPLES)
        self._pressure_trend: deque[float] = deque(maxlen=TREND_SAMPLES)
        self._flow_trend: deque[float] = deque(maxlen=TREND_SAMPLES)
        self._motor_trend: deque[float] = deque(maxlen=TREND_SAMPLES)
        self._events: deque[Event] = deque(maxlen=MAX_EVENTS)

        self._dio.set_mode(ALARM_OUTPUT, Mode.OUTPUT)
        self._leds.set(3, Color.BLUE)
        self._log("ok", f"Application v{version} started")

    async def tick(self) -> None:
        self._status = self._system.read()
        if self._status.board_temp_c is not None:
            self._temp_trend.append(self._status.board_temp_c)

        was_online = self._reading is not None
        self._reading = await self._pump.read()
        if self._reading is not None:
            self._pressure_trend.append(self._reading.pressure_bar)
            self._flow_trend.append(self._reading.flow_m3h)
            self._motor_trend.append(self._reading.motor_temp_c)
        if was_online != (self._reading is not None):
            if self._reading is not None:
                self._log("ok", "Modbus link to Pump Station 01 established")
            else:
                self._log("warn", "Modbus link to Pump Station 01 lost")

        self._evaluate_alarm()

    async def poll_vision(self) -> bool:
        """Fetch the camera status. Returns True when someone entered or left the view."""
        if self._vision is None:
            return False
        before = self._people()
        self._vision_reading = await self._vision.read()
        after = self._people()
        if before == after:
            return False
        if after > 0 and before == 0:
            self._log("warn", "Person detected in zone")
        elif after == 0:
            self._log("ok", "Zone clear")
        self._drive_alarm_outputs()
        return True

    def _people(self) -> int:
        return self._vision_reading.people if self._vision_reading else 0

    async def handle(self, command: Command) -> None:
        """Apply a UI command. Raises ValueError when the hardware cannot do it."""
        match command:
            case SetLed(id=led, color=color):
                if led == ALARM_LED:
                    self._idle_led_color = color
                    self._drive_alarm_outputs()
                else:
                    self._leds.set(led, color)
                self._log("info", f"LED L{led} set to {color}")
            case SetPumpRunning(run=run):
                await self._pump.set_running(run)
                self._log(
                    "ok" if run else "warn", f"Pump {'started' if run else 'stopped'} from console"
                )
            case InjectSurge():
                await self._pump.inject_surge()
                self._log("info", "Pressure surge injected into the simulation")
            case SetThreshold(value=value):
                self._threshold_bar = value
                self._evaluate_alarm()
            case SetDioMode(id=channel, mode=mode):
                self._dio.set_mode(channel, mode)
                if channel == ALARM_OUTPUT:
                    self._idle_output_closed = False
                    self._drive_alarm_outputs()
                self._log("info", f"DIO{channel} configured as {mode.name.lower()}")
            case SetDioOutput(id=channel, on=closed):
                if channel == ALARM_OUTPUT:
                    self._idle_output_closed = closed
                    self._drive_alarm_outputs()
                else:
                    self._dio.set_output(channel, closed)
                self._log("info", f"DO{channel} {'closed' if closed else 'opened'}")

    def _evaluate_alarm(self) -> None:
        alarm = self._reading is not None and self._reading.pressure_bar > self._threshold_bar
        if alarm != self._alarm:
            self._alarm = alarm
            if alarm and self._reading is not None:
                self._log(
                    "danger",
                    f"Pressure {self._reading.pressure_bar:.1f} bar "
                    f"above threshold {self._threshold_bar:.1f} bar",
                )
            else:
                self._log("ok", "Pressure back to normal")
        self._drive_alarm_outputs()

    def _drive_alarm_outputs(self) -> None:
        danger = self._alarm or self._people() > 0
        self._leds.set(ALARM_LED, Color.RED if danger else self._idle_led_color)
        if self._dio.mode(ALARM_OUTPUT) is Mode.OUTPUT:
            self._dio.set_output(ALARM_OUTPUT, danger or self._idle_output_closed)

    def _log(self, level: str, text: str) -> None:
        self._events.appendleft(Event(datetime.now(UTC), level, text))

    def snapshot(self) -> dict[str, Any]:
        """Full UI state as JSON-ready data."""
        status, reading, seen = self._status, self._reading, self._vision_reading
        vision = None
        if self._vision is not None:
            vision = {
                "online": seen is not None,
                "stream": "/api/camera",
                "people": seen.people if seen else 0,
                "inferenceMs": seen.inference_ms if seen else None,
                "fps": seen.fps if seen else None,
                "accelerator": seen.accelerator if seen else None,
                "recorded": seen.recorded if seen else False,
            }
        return {
            "version": self._version,
            "device": status.hostname,
            "os": status.os_version,
            "uptime": status.uptime_s,
            "leds": {str(led): color for led, color in self._leds.colors().items()},
            "temp": status.board_temp_c,
            "tempTrend": list(self._temp_trend),
            "cpu": status.cpu_percent,
            "memory": {"used": status.memory_used_mb, "total": status.memory_total_mb},
            "storage": {"used": status.storage_used_gb, "total": status.storage_total_gb},
            "links": [
                {
                    "name": link.label,
                    "up": link.up,
                    "address": link.address,
                    "speed": link.speed_mbps,
                }
                for link in status.links
            ],
            "pump": {
                "online": reading is not None,
                "simulated": self._pump.simulated,
                "running": reading.running if reading else False,
                "alarm": self._alarm,
                "threshold": self._threshold_bar,
                "pressure": reading.pressure_bar if reading else None,
                "flow": reading.flow_m3h if reading else None,
                "motorTemp": reading.motor_temp_c if reading else None,
                "pressureTrend": list(self._pressure_trend),
                "flowTrend": list(self._flow_trend),
                "motorTrend": list(self._motor_trend),
            },
            "dio": [
                {
                    "id": channel,
                    "mode": self._dio.mode(channel),
                    "active": self._dio.is_active(channel),
                    "label": DIO_LABELS[channel],
                }
                for channel in CHANNELS
            ],
            "vision": vision,
            "events": [
                {"time": event.time.isoformat(), "level": event.level, "text": event.text}
                for event in self._events
            ],
        }
