"""Isolated digital I/O channels DIO1 to DIO3 on the terminal block.

Every channel has an input path (optocoupler, read back on DIx_RB) and an
output path (solid-state relay closing the contact between +DIOx and -DIOx).
Each path has its own enable line. Only one path is enabled at a time: with
both enabled, closing the output would also drive the input optocoupler.
"""

from abc import ABC, abstractmethod
from enum import StrEnum

CHANNELS = (1, 2, 3)


class Mode(StrEnum):
    INPUT = "in"
    OUTPUT = "out"


class DigitalIo(ABC):
    def __init__(self) -> None:
        self._modes = dict.fromkeys(CHANNELS, Mode.INPUT)
        self._closed = dict.fromkeys(CHANNELS, False)
        for channel in CHANNELS:
            self._apply(channel)

    def mode(self, channel: int) -> Mode:
        return self._modes[channel]

    def set_mode(self, channel: int, mode: Mode) -> None:
        """Switch a channel between input and output. An output always starts open."""
        self._check(channel)
        self._modes[channel] = mode
        self._closed[channel] = False
        self._apply(channel)

    def set_output(self, channel: int, closed: bool) -> None:
        self._check(channel)
        if self._modes[channel] is not Mode.OUTPUT:
            raise ValueError(f"DIO{channel} is configured as an input")
        if closed != self._closed[channel]:
            self._closed[channel] = closed
            self._apply(channel)

    def is_active(self, channel: int) -> bool:
        """Input: voltage present on the terminals. Output: contact closed."""
        self._check(channel)
        if self._modes[channel] is Mode.OUTPUT:
            return self._closed[channel]
        return self._read_input(channel)

    def _apply(self, channel: int) -> None:
        output = self._modes[channel] is Mode.OUTPUT
        self._drive(
            channel, input_enabled=not output, contact_closed=output and self._closed[channel]
        )

    @staticmethod
    def _check(channel: int) -> None:
        if channel not in CHANNELS:
            raise ValueError(f"No channel DIO{channel}")

    @abstractmethod
    def _drive(self, channel: int, *, input_enabled: bool, contact_closed: bool) -> None: ...

    @abstractmethod
    def _read_input(self, channel: int) -> bool: ...


class MockDigitalIo(DigitalIo):
    """Inputs stay low unless a test or demo sets them."""

    def __init__(self) -> None:
        self.inputs = dict.fromkeys(CHANNELS, False)
        super().__init__()

    def _drive(self, channel: int, *, input_enabled: bool, contact_closed: bool) -> None:
        pass

    def _read_input(self, channel: int) -> bool:
        return self.inputs[channel]
