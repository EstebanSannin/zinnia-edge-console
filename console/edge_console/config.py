"""Runtime settings, read from environment variables."""

import os
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    version: str
    hardware: str  # "zinnia" or "mock"
    port: int
    static_dir: Path
    os_release: Path
    pump_host: str
    pump_port: int
    pump_simulated: bool
    vision_url: str | None

    @classmethod
    def from_env(cls) -> "Settings":
        env = os.environ
        return cls(
            version=env.get("APP_VERSION", version("edge-console")),
            hardware=env.get("HARDWARE", "mock"),
            port=int(env.get("PORT", "8080")),
            static_dir=Path(env.get("STATIC_DIR", "frontend")),
            os_release=Path(env.get("OS_RELEASE", "/etc/os-release")),
            pump_host=env.get("PUMP_HOST", "127.0.0.1"),
            pump_port=int(env.get("PUMP_PORT", "5020")),
            pump_simulated=env.get("PUMP_SIMULATED", "true").lower() == "true",
            vision_url=env.get("VISION_URL") or None,
        )
