"""Capture, detect, annotate and publish, on a background thread."""

import logging
import threading
import time
from dataclasses import dataclass

import cv2

from .camera import Camera, Frame
from .detections import Detection, Presence
from .detector import PersonDetector

log = logging.getLogger(__name__)

_BOX_COLOR = (7, 193, 255)  # Torizon amber, BGR
_TEXT_COLOR = (46, 23, 0)
_SMOOTHING = 0.1
_JPEG_QUALITY = 80


@dataclass(frozen=True)
class Status:
    online: bool
    people: int
    inference_ms: float
    fps: float
    accelerator: str
    recorded: bool


def annotate(frame: Frame, people: list[Detection]) -> None:
    """Draw a labelled box around every person, in place."""
    height, width = frame.shape[:2]
    for person in people:
        left, top = int(person.left * width), int(person.top * height)
        right, bottom = int(person.right * width), int(person.bottom * height)
        cv2.rectangle(frame, (left, top), (right, bottom), _BOX_COLOR, 3)
        label = f"person {person.score:.0%}"
        (text_width, text_height), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
        label_top = max(0, top - text_height - 10)
        cv2.rectangle(
            frame, (left, label_top), (left + text_width + 10, label_top + text_height + 10),
            _BOX_COLOR, cv2.FILLED,
        )  # fmt: skip
        cv2.putText(
            frame, label, (left + 5, label_top + text_height + 4),
            cv2.FONT_HERSHEY_SIMPLEX, 0.6, _TEXT_COLOR, 2, cv2.LINE_AA,
        )  # fmt: skip


class Pipeline:
    def __init__(self, camera: Camera, detector: PersonDetector) -> None:
        self._camera = camera
        self._detector = detector
        self._presence = Presence()
        self._lock = threading.Lock()
        self._jpeg: bytes | None = None
        self._sequence = 0
        self._status = Status(False, 0, 0.0, 0.0, detector.accelerator, camera.recorded)
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="vision", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=3)

    def status(self) -> Status:
        with self._lock:
            return self._status

    def latest_jpeg(self) -> tuple[int, bytes | None]:
        """Return a counter that changes with every new frame, and the frame."""
        with self._lock:
            return self._sequence, self._jpeg

    def _run(self) -> None:
        inference_ms = fps = 0.0
        last_frame_at = time.monotonic()
        while not self._stop.is_set():
            frame = self._camera.read()
            if frame is None:
                self._publish(None, Status(False, 0, 0.0, 0.0, self._detector.accelerator,
                                           self._camera.recorded))  # fmt: skip
                continue
            try:
                people, elapsed_ms = self._detector.detect(frame)
            except Exception:
                log.exception("Inference failed")
                time.sleep(1.0)
                continue

            now = time.monotonic()
            instant_fps = 1.0 / max(now - last_frame_at, 1e-3)
            last_frame_at = now
            # Exponential smoothing keeps the numbers readable on screen.
            inference_ms += (elapsed_ms - inference_ms) * (_SMOOTHING if inference_ms else 1)
            fps += (instant_fps - fps) * (_SMOOTHING if fps else 1)

            annotate(frame, people)
            ok, jpeg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, _JPEG_QUALITY])
            if not ok:
                continue
            count = self._presence.update(len(people), now)
            self._publish(
                jpeg.tobytes(),
                Status(True, count, inference_ms, fps, self._detector.accelerator,
                       self._camera.recorded),
            )  # fmt: skip

    def _publish(self, jpeg: bytes | None, status: Status) -> None:
        with self._lock:
            if jpeg is not None:
                self._jpeg = jpeg
                self._sequence += 1
            self._status = status
