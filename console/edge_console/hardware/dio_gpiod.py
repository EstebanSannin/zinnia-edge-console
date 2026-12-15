"""Digital I/O through the GPIO character device. Linux only.

The Zinnia device tree names the lines DIx_EN, DIx_RB and DOx_EN, so they are
looked up by name and no chip or offset numbers are hard-coded.
"""

from pathlib import Path

import gpiod
from gpiod.line import Direction, Value

from .dio import CHANNELS, DigitalIo

_CONSUMER = "edge-console"


class _Line:
    def __init__(self, name: str, direction: Direction) -> None:
        self._chip, self._offset = self._find(name)
        self._request = gpiod.request_lines(
            self._chip,
            consumer=_CONSUMER,
            config={self._offset: gpiod.LineSettings(direction=direction)},
        )

    @staticmethod
    def _find(name: str) -> tuple[str, int]:
        for path in sorted(Path("/dev").glob("gpiochip*")):
            with gpiod.Chip(str(path)) as chip:
                try:
                    return str(path), chip.line_offset_from_id(name)
                except OSError:
                    continue
        raise LookupError(f"GPIO line {name} not found. Is the Zinnia device tree loaded?")

    def set(self, on: bool) -> None:
        self._request.set_value(self._offset, Value.ACTIVE if on else Value.INACTIVE)

    def get(self) -> bool:
        return bool(self._request.get_value(self._offset) == Value.ACTIVE)


class GpiodDigitalIo(DigitalIo):
    def __init__(self) -> None:
        self._input_enable = {ch: _Line(f"DI{ch}_EN", Direction.OUTPUT) for ch in CHANNELS}
        self._output_enable = {ch: _Line(f"DO{ch}_EN", Direction.OUTPUT) for ch in CHANNELS}
        self._readback = {ch: _Line(f"DI{ch}_RB", Direction.INPUT) for ch in CHANNELS}
        super().__init__()

    def _drive(self, channel: int, *, input_enabled: bool, contact_closed: bool) -> None:
        # Open the contact before enabling the input, and the reverse when closing.
        if contact_closed:
            self._input_enable[channel].set(input_enabled)
            self._output_enable[channel].set(True)
        else:
            self._output_enable[channel].set(False)
            self._input_enable[channel].set(input_enabled)

    def _read_input(self, channel: int) -> bool:
        return self._readback[channel].get()
