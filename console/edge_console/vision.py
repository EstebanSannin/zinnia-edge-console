"""Client for the vision service, which runs as a separate container."""

from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Protocol

import httpx


@dataclass(frozen=True)
class VisionReading:
    people: int
    inference_ms: float
    fps: float
    accelerator: str
    recorded: bool


class VisionSource(Protocol):
    async def read(self) -> VisionReading | None:
        """Return the latest detection status, or None while there is no video."""


# Content type of the vision service's MJPEG stream.
STREAM_MEDIA_TYPE = "multipart/x-mixed-replace; boundary=frame"


class HttpVisionSource:
    def __init__(self, base_url: str) -> None:
        self._client = httpx.AsyncClient(base_url=base_url, timeout=1.0)

    async def stream(self) -> AsyncIterator[bytes]:
        """Relay the annotated video stream until either side closes it."""
        timeout = httpx.Timeout(1.0, read=5.0)
        try:
            async with self._client.stream("GET", "/stream", timeout=timeout) as response:
                async for chunk in response.aiter_raw():
                    yield chunk
        except httpx.HTTPError:
            return

    async def read(self) -> VisionReading | None:
        try:
            response = await self._client.get("/status")
            response.raise_for_status()
            status = response.json()
        except (httpx.HTTPError, ValueError):
            return None
        if not status["online"]:
            return None
        return VisionReading(
            people=status["people"],
            inference_ms=status["inference_ms"],
            fps=status["fps"],
            accelerator=status["accelerator"],
            recorded=status["recorded"],
        )
