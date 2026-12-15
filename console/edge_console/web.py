"""HTTP and WebSocket front end."""

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from .commands import command_adapter
from .config import Settings
from .engine import Engine
from .hardware.dio import DigitalIo, MockDigitalIo
from .hardware.leds import Leds, MockLeds, SysfsLeds
from .hardware.system import LinuxSystemMonitor, MockSystemMonitor, SystemMonitor
from .machine import ModbusPumpStation
from .vision import STREAM_MEDIA_TYPE, HttpVisionSource

log = logging.getLogger(__name__)

TICK_PERIOD_S = 1.0
# The camera is polled faster so the alarm LED reacts without a visible delay.
VISION_PERIOD_S = 0.2


def build_engine(settings: Settings, vision: HttpVisionSource | None) -> Engine:
    leds: Leds
    dio: DigitalIo
    system: SystemMonitor
    if settings.hardware == "zinnia":
        from .hardware.dio_gpiod import GpiodDigitalIo  # needs Linux and libgpiod

        leds, dio = SysfsLeds(), GpiodDigitalIo()
        system = LinuxSystemMonitor(os_release=settings.os_release)
    else:
        leds, dio, system = MockLeds(), MockDigitalIo(), MockSystemMonitor()
    pump = ModbusPumpStation(
        settings.pump_host, settings.pump_port, simulated=settings.pump_simulated
    )
    return Engine(
        version=settings.version, leds=leds, dio=dio, system=system, pump=pump, vision=vision
    )


class Hub:
    """Connected browsers. Every one of them gets every state update."""

    def __init__(self) -> None:
        self._clients: set[WebSocket] = set()

    async def join(self, client: WebSocket) -> None:
        await client.accept()
        self._clients.add(client)

    def leave(self, client: WebSocket) -> None:
        self._clients.discard(client)

    async def broadcast(self, state: dict[str, Any]) -> None:
        for client in list(self._clients):
            try:
                await client.send_json(state)
            except (WebSocketDisconnect, RuntimeError):
                self.leave(client)


def create_app(settings: Settings, engine: Engine | None = None) -> FastAPI:
    vision = HttpVisionSource(settings.vision_url) if settings.vision_url else None
    engine = engine or build_engine(settings, vision)
    hub = Hub()

    async def poll_gateway() -> None:
        while True:
            try:
                await engine.tick()
                await hub.broadcast(engine.snapshot())
            except Exception:
                log.exception("Tick failed")
            await asyncio.sleep(TICK_PERIOD_S)

    async def poll_camera() -> None:
        while True:
            try:
                if await engine.poll_vision():
                    await hub.broadcast(engine.snapshot())
            except Exception:
                log.exception("Camera poll failed")
            await asyncio.sleep(VISION_PERIOD_S)

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        tasks = [asyncio.create_task(poll_gateway()), asyncio.create_task(poll_camera())]
        yield
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    app = FastAPI(title="Zinnia Edge Console", version=settings.version, lifespan=lifespan)

    @app.get("/api/state")
    def state() -> dict[str, Any]:
        return engine.snapshot()

    @app.get("/api/camera")
    def camera() -> StreamingResponse:
        """Camera video with detections drawn in, relayed from the vision service."""
        if vision is None:
            raise HTTPException(status_code=404, detail="No camera service configured")
        return StreamingResponse(
            vision.stream(), media_type=STREAM_MEDIA_TYPE, headers={"Cache-Control": "no-store"}
        )

    @app.websocket("/ws")
    async def websocket(client: WebSocket) -> None:
        await hub.join(client)
        try:
            await client.send_json(engine.snapshot())
            while True:
                message = await client.receive_json()
                try:
                    await engine.handle(command_adapter.validate_python(message))
                except (ValidationError, ValueError) as error:
                    await client.send_json({"error": str(error)})
                    continue
                await hub.broadcast(engine.snapshot())
        except WebSocketDisconnect:
            pass
        finally:
            hub.leave(client)

    if settings.static_dir.is_dir():
        app.mount("/", StaticFiles(directory=settings.static_dir, html=True), name="ui")
    return app
