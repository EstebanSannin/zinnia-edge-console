"""Turn raw SSD model output into person detections, and smooth presence over time."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

# Index of "person" in the COCO label map used by SSD MobileNet.
PERSON_CLASS = 0


@dataclass(frozen=True)
class Detection:
    """A detected person. Coordinates are fractions of the frame size."""

    score: float
    left: float
    top: float
    right: float
    bottom: float


def select_people(
    boxes: NDArray[np.float32],
    classes: NDArray[np.float32],
    scores: NDArray[np.float32],
    min_score: float,
) -> list[Detection]:
    """Keep confident person detections. SSD boxes come as (top, left, bottom, right)."""
    people = []
    for box, cls, score in zip(boxes, classes, scores, strict=True):
        if int(cls) != PERSON_CLASS or score < min_score:
            continue
        top, left, bottom, right = (float(min(1.0, max(0.0, v))) for v in box)
        people.append(Detection(float(score), left, top, right, bottom))
    return people


class Presence:
    """Number of people in view, held for a moment after the last detection.

    A detector misses a person on the odd frame. Without the hold, every miss
    would clear the alarm and raise it again one frame later.
    """

    def __init__(self, hold_s: float = 1.0) -> None:
        self._hold_s = hold_s
        self._count = 0
        self._last_seen = float("-inf")

    def update(self, detected: int, now: float) -> int:
        if detected > 0:
            self._count = detected
            self._last_seen = now
        elif now - self._last_seen > self._hold_s:
            self._count = 0
        return self._count
