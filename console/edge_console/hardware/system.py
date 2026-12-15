"""Gateway health: board temperature, load, memory, storage and network links."""

import os
import socket
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

import psutil

# Kernel interface name -> label printed on the enclosure.
_INTERFACES = {"ethernet0": "ETH1", "ethernet1": "ETH2", "mlan0": "Wi-Fi"}

# The carrier-board sensor. The module has a second TMP1075 at another address.
_BOARD_SENSOR = ("tmp1075", "004f")


@dataclass(frozen=True)
class NetworkLink:
    label: str
    up: bool
    address: str | None
    speed_mbps: int | None


@dataclass(frozen=True)
class SystemStatus:
    hostname: str
    os_version: str
    uptime_s: int
    board_temp_c: float | None
    cpu_percent: float
    memory_used_mb: int
    memory_total_mb: int
    storage_used_gb: float
    storage_total_gb: float
    links: list[NetworkLink]


class SystemMonitor(ABC):
    @abstractmethod
    def read(self) -> SystemStatus: ...


class LinuxSystemMonitor(SystemMonitor):
    def __init__(
        self,
        os_release: Path = Path("/etc/os-release"),
        hwmon_root: Path = Path("/sys/class/hwmon"),
    ) -> None:
        self._os_version = _read_os_version(os_release)
        self._temp_input = _find_board_sensor(hwmon_root)
        psutil.cpu_percent()  # prime the counter; the first call always returns 0

    def read(self) -> SystemStatus:
        memory = psutil.virtual_memory()
        storage = psutil.disk_usage("/")
        return SystemStatus(
            hostname=socket.gethostname(),
            os_version=self._os_version,
            uptime_s=int(float(Path("/proc/uptime").read_text().split()[0])),
            board_temp_c=self._board_temperature(),
            cpu_percent=psutil.cpu_percent(),
            memory_used_mb=(memory.total - memory.available) // 2**20,
            memory_total_mb=memory.total // 2**20,
            storage_used_gb=round(storage.used / 2**30, 1),
            storage_total_gb=round(storage.total / 2**30, 1),
            links=_read_links(),
        )

    def _board_temperature(self) -> float | None:
        if self._temp_input is None:
            return None
        try:
            return int(self._temp_input.read_text()) / 1000
        except (OSError, ValueError):
            return None


def _read_os_version(os_release: Path) -> str:
    try:
        for line in os_release.read_text().splitlines():
            key, _, value = line.partition("=")
            if key == "VERSION":
                return value.strip('"')
    except OSError:
        pass
    return "unknown"


def _find_board_sensor(hwmon_root: Path) -> Path | None:
    name, address = _BOARD_SENSOR
    for hwmon in sorted(hwmon_root.glob("hwmon*")):
        try:
            if (hwmon / "name").read_text().strip() != name:
                continue
            if os.path.realpath(hwmon / "device").endswith(address):
                return hwmon / "temp1_input"
        except OSError:
            continue
    return None


def _read_links() -> list[NetworkLink]:
    stats = psutil.net_if_stats()
    addresses = psutil.net_if_addrs()
    links = []
    for interface, label in _INTERFACES.items():
        stat = stats.get(interface)
        ipv4 = next(
            (a.address for a in addresses.get(interface, []) if a.family == socket.AF_INET), None
        )
        up = bool(stat and stat.isup and ipv4)
        links.append(
            NetworkLink(
                label=label,
                up=up,
                address=ipv4,
                speed_mbps=stat.speed if up and stat and stat.speed > 0 else None,
            )
        )
    return links


class MockSystemMonitor(SystemMonitor):
    """Plausible, slowly moving values for laptops and tests."""

    def __init__(self) -> None:
        self._ticks = 0

    def read(self) -> SystemStatus:
        self._ticks += 1
        wobble = (self._ticks % 20) / 20
        return SystemStatus(
            hostname="zinnia-mock",
            os_version="mock",
            uptime_s=3600 + self._ticks,
            board_temp_c=33.5 + wobble,
            cpu_percent=10 + 6 * wobble,
            memory_used_mb=600,
            memory_total_mb=3926,
            storage_used_gb=0.9,
            storage_total_gb=29.5,
            links=[
                NetworkLink("ETH1", True, "192.0.2.10", 1000),
                NetworkLink("ETH2", False, None, None),
                NetworkLink("Wi-Fi", False, None, None),
            ],
        )
