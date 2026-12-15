import numpy as np
import pytest

from vision_service.detections import Presence, select_people


def arrays(
    boxes: list[list[float]], classes: list[int], scores: list[float]
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    return (
        np.array(boxes, dtype=np.float32),
        np.array(classes, dtype=np.float32),
        np.array(scores, dtype=np.float32),
    )


def test_keeps_confident_people_only() -> None:
    boxes, classes, scores = arrays(
        [[0.1, 0.2, 0.9, 0.6], [0.0, 0.0, 0.5, 0.5], [0.2, 0.2, 0.4, 0.4]],
        [0, 0, 61],  # person, person, chair
        [0.9, 0.3, 0.95],
    )
    people = select_people(boxes, classes, scores, min_score=0.5)
    assert len(people) == 1
    assert abs(people[0].score - 0.9) < 1e-6


def test_converts_box_order_and_clamps_to_the_frame() -> None:
    boxes, classes, scores = arrays([[-0.1, 0.2, 1.3, 0.6]], [0], [0.8])
    person = select_people(boxes, classes, scores, min_score=0.5)[0]
    assert (person.left, person.top, person.right, person.bottom) == pytest.approx(
        (0.2, 0.0, 0.6, 1.0)
    )


def test_presence_survives_a_missed_frame() -> None:
    presence = Presence(hold_s=1.0)
    assert presence.update(1, now=10.0) == 1
    assert presence.update(0, now=10.1) == 1
    assert presence.update(0, now=10.9) == 1


def test_presence_clears_after_the_hold_time() -> None:
    presence = Presence(hold_s=1.0)
    presence.update(2, now=10.0)
    assert presence.update(0, now=11.2) == 0


def test_presence_starts_empty() -> None:
    assert Presence().update(0, now=0.0) == 0
