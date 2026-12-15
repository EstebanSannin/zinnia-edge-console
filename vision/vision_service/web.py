"""HTTP API: the annotated MJPEG stream and the detection status."""

import asyncio
from collections.abc import AsyncIterator
from dataclasses import asdict
from typing import Any

from fastapi import FastAPI
from fastapi.responses import StreamingResponse

from .pipeline import Pipeline

_BOUNDARY = "frame"
_POLL_S = 0.02


def create_app(pipeline: Pipeline) -> FastAPI:
    app = FastAPI(title="Zinnia Vision Service")

    @app.get("/status")
    def status() -> dict[str, Any]:
        return asdict(pipeline.status())

    @app.get("/stream")
    def stream() -> StreamingResponse:
        async def frames() -> AsyncIterator[bytes]:
            sent = -1
            while True:
                sequence, jpeg = pipeline.latest_jpeg()
                if jpeg is None or sequence == sent:
                    await asyncio.sleep(_POLL_S)
                    continue
                sent = sequence
                yield (
                    (
                        f"--{_BOUNDARY}\r\nContent-Type: image/jpeg\r\n"
                        f"Content-Length: {len(jpeg)}\r\n\r\n"
                    ).encode()
                    + jpeg
                    + b"\r\n"
                )

        return StreamingResponse(
            frames(),
            media_type=f"multipart/x-mixed-replace; boundary={_BOUNDARY}",
            headers={"Cache-Control": "no-store"},
        )

    return app
