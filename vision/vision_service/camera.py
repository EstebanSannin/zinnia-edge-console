"""Frame source: a USB camera, or a video file played in a loop."""

import fcntl
import logging
import os
import struct
import time
from pathlib import Path

import cv2
import numpy as np
from numpy.typing import NDArray

log = logging.getLogger(__name__)

Frame = NDArray[np.uint8]

WIDTH, HEIGHT = 640, 480

# One buffer fills while the other is being processed. With a single buffer the
# driver has nowhere to put the next frame, and every second one is lost.
_BUFFERS = 2

_VIDIOC_S_CTRL = 0xC008561C
_V4L2_CID_EXPOSURE_AUTO_PRIORITY = 0x009A0903


def find_usb_camera(sysfs: Path = Path("/sys/class/video4linux")) -> str | None:
    """Return the capture node of the first USB camera.

    The SoC's own video nodes (ISP, codecs) take the low numbers, and a UVC
    camera registers a second node for metadata, so /dev/video0 is rarely right.
    """
    for node in sorted(sysfs.glob("video*"), key=lambda p: int(p.name.removeprefix("video"))):
        try:
            on_usb = "/usb" in os.path.realpath(node / "device")
            is_capture_node = (node / "index").read_text().strip() == "0"
        except OSError:
            continue
        if on_usb and is_capture_node:
            return f"/dev/{node.name}"
    return None


def hold_frame_rate(device: str) -> None:
    """Stop the camera from lowering its frame rate to expose longer in dim light."""
    control = struct.pack("Ii", _V4L2_CID_EXPOSURE_AUTO_PRIORITY, 0)
    try:
        with open(device, "rb") as node:
            fcntl.ioctl(node, _VIDIOC_S_CTRL, control)
    except OSError as error:
        log.info("Camera %s keeps its own exposure policy: %s", device, error)


class Camera:
    """Reads frames from `source`. Reopens the source when it stops delivering."""

    def __init__(self, source: str) -> None:
        self.source = source
        self.recorded = not source.startswith("/dev/")
        self._capture: cv2.VideoCapture | None = None
        self._frame_period_s = 0.0

    def read(self) -> Frame | None:
        if self._capture is None and not self._open():
            time.sleep(1.0)
            return None
        assert self._capture is not None
        ok, frame = self._capture.read()
        if not ok and self.recorded:
            self._capture.set(cv2.CAP_PROP_POS_FRAMES, 0)  # loop the clip
            ok, frame = self._capture.read()
        if not ok:
            log.warning("Lost video source %s", self.source)
            self._capture.release()
            self._capture = None
            return None
        if self.recorded:
            time.sleep(self._frame_period_s)
        return np.asarray(frame, dtype=np.uint8)

    def _open(self) -> bool:
        if self.recorded:
            capture = cv2.VideoCapture(self.source)
            self._frame_period_s = 1.0 / (capture.get(cv2.CAP_PROP_FPS) or 25.0)
        else:
            capture = cv2.VideoCapture(self.source, cv2.CAP_V4L2)
            capture.set(cv2.CAP_PROP_FRAME_WIDTH, WIDTH)
            capture.set(cv2.CAP_PROP_FRAME_HEIGHT, HEIGHT)
            capture.set(cv2.CAP_PROP_BUFFERSIZE, _BUFFERS)
            hold_frame_rate(self.source)
        if not capture.isOpened():
            log.warning("Cannot open video source %s", self.source)
            return False
        log.info("Opened video source %s", self.source)
        self._capture = capture
        return True
