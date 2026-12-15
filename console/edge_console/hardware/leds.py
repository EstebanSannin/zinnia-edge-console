"""Front-panel status LEDs L1 to L4.

Each LED is an RGB package, but not every channel is wired to a GPIO:
the green channels of L1 and L2 are tied to power rails and are always on,
and L2 has no controllable channel at all.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


class Color(StrEnum):
    OFF = "off"
    RED = "red"
    GREEN = "green"
    BLUE = "blue"
    YELLOW = "yellow"
    CYAN = "cyan"
    MAGENTA = "magenta"
    WHITE = "white"


_CHANNELS: dict[Color, frozenset[str]] = {
    Color.OFF: frozenset(),
    Color.RED: frozenset({"red"}),
    Color.GREEN: frozenset({"green"}),
    Color.BLUE: frozenset({"blue"}),
    Color.YELLOW: frozenset({"red", "green"}),
    Color.CYAN: frozenset({"green", "blue"}),
    Color.MAGENTA: frozenset({"red", "blue"}),
    Color.WHITE: frozenset({"red", "green", "blue"}),
}


@dataclass(frozen=True)
class LedWiring:
    controllable: frozenset[str]
    always_on: frozenset[str] = frozenset()

    def supports(self, color: Color) -> bool:
        channels = _CHANNELS[color]
        return self.always_on <= channels <= (self.controllable | self.always_on)


WIRING: dict[int, LedWiring] = {
    1: LedWiring(controllable=frozenset({"red", "blue"}), always_on=frozenset({"green"})),
    2: LedWiring(controllable=frozenset(), always_on=frozenset({"green"})),
    3: LedWiring(controllable=frozenset({"red", "green", "blue"})),
    4: LedWiring(controllable=frozenset({"red", "green", "blue"})),
}


def supported_colors(led: int) -> list[Color]:
    return [color for color in Color if WIRING[led].supports(color)]


class Leds(ABC):
    """Keeps the requested colour of every LED and drives the changed channels."""

    def __init__(self) -> None:
        self._colors: dict[int, Color] = {}
        for led, wiring in WIRING.items():
            self._colors[led] = Color.GREEN if wiring.always_on else Color.OFF
            for channel in wiring.controllable:
                self._write(led, channel, on=False)

    def get(self, led: int) -> Color:
        return self._colors[led]

    def colors(self) -> dict[int, Color]:
        return dict(self._colors)

    def set(self, led: int, color: Color) -> None:
        wiring = WIRING.get(led)
        if wiring is None:
            raise ValueError(f"No LED L{led}")
        if not wiring.supports(color):
            raise ValueError(f"LED L{led} cannot show {color}")
        if color == self._colors[led]:
            return
        for channel in wiring.controllable:
            self._write(led, channel, on=channel in _CHANNELS[color])
        self._colors[led] = color

    @abstractmethod
    def _write(self, led: int, channel: str, *, on: bool) -> None: ...


class SysfsLeds(Leds):
    """LEDs exposed by the kernel as /sys/class/leds/<channel>:status-<n>."""

    def __init__(self, root: Path = Path("/sys/class/leds")) -> None:
        self._root = root
        super().__init__()

    def _write(self, led: int, channel: str, *, on: bool) -> None:
        (self._root / f"{channel}:status-{led}" / "brightness").write_text("1" if on else "0")


class MockLeds(Leds):
    def _write(self, led: int, channel: str, *, on: bool) -> None:
        pass
