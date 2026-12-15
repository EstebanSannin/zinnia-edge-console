import logging
import os
from pathlib import Path

import uvicorn

from .camera import Camera, find_usb_camera
from .detector import PersonDetector
from .pipeline import Pipeline
from .web import create_app

log = logging.getLogger(__name__)

# Character device of the NPU kernel driver. It is missing when the device tree
# leaves the NPU disabled, and the VX delegate cannot work without it.
NPU_DEVICE = Path("/dev/galcore")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    env = os.environ
    # VIDEO_SOURCE is a camera node such as /dev/video2, or a video file to loop.
    source = env.get("VIDEO_SOURCE") or find_usb_camera() or "/dev/video0"
    delegate = env.get("DELEGATE")
    if delegate and not NPU_DEVICE.exists():
        log.warning("%s not found, running detection on the CPU", NPU_DEVICE)
        delegate = None
    detector = PersonDetector(
        Path(env.get("MODEL", "/opt/models/detect.tflite")),
        delegate=Path(delegate) if delegate else None,
        min_score=float(env.get("MIN_SCORE", "0.5")),
    )
    pipeline = Pipeline(Camera(source), detector)
    pipeline.start()
    try:
        uvicorn.run(
            create_app(pipeline), host="0.0.0.0", port=int(env.get("PORT", "8081")),
            log_level="warning",
        )  # fmt: skip
    finally:
        pipeline.stop()


if __name__ == "__main__":
    main()
