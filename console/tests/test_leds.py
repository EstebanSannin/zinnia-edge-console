from pathlib import Path

import pytest

from edge_console.hardware.leds import Color, SysfsLeds, supported_colors


@pytest.fixture
def sysfs(tmp_path: Path) -> Path:
    for name in (
        "red:status-1", "blue:status-1",
        "red:status-3", "green:status-3", "blue:status-3",
        "red:status-4", "green:status-4", "blue:status-4",
    ):  # fmt: skip
        (tmp_path / name).mkdir()
        (tmp_path / name / "brightness").write_text("1")
    return tmp_path


def channel(sysfs: Path, name: str) -> str:
    return (sysfs / name / "brightness").read_text()


def test_all_channels_are_switched_off_at_start(sysfs: Path) -> None:
    SysfsLeds(sysfs)
    assert {channel(sysfs, p.name) for p in sysfs.iterdir()} == {"0"}


def test_mixed_colour_drives_two_channels(sysfs: Path) -> None:
    leds = SysfsLeds(sysfs)
    leds.set(3, Color.YELLOW)
    assert channel(sysfs, "red:status-3") == "1"
    assert channel(sysfs, "green:status-3") == "1"
    assert channel(sysfs, "blue:status-3") == "0"
    assert leds.get(3) is Color.YELLOW


def test_l1_green_is_always_on() -> None:
    assert supported_colors(1) == [Color.GREEN, Color.YELLOW, Color.CYAN, Color.WHITE]


def test_l1_yellow_only_adds_red(sysfs: Path) -> None:
    leds = SysfsLeds(sysfs)
    leds.set(1, Color.YELLOW)
    assert channel(sysfs, "red:status-1") == "1"
    assert channel(sysfs, "blue:status-1") == "0"


def test_l1_cannot_be_red_or_off(sysfs: Path) -> None:
    leds = SysfsLeds(sysfs)
    for color in (Color.RED, Color.OFF):
        with pytest.raises(ValueError, match="cannot show"):
            leds.set(1, color)


def test_l2_is_fixed(sysfs: Path) -> None:
    leds = SysfsLeds(sysfs)
    assert supported_colors(2) == [Color.GREEN]
    with pytest.raises(ValueError, match="cannot show"):
        leds.set(2, Color.BLUE)


def test_unknown_led_is_rejected(sysfs: Path) -> None:
    with pytest.raises(ValueError, match="No LED"):
        SysfsLeds(sysfs).set(7, Color.RED)
