"""SSD MobileNet person detector on LiteRT (TensorFlow Lite)."""

import logging
import time
from pathlib import Path

import cv2
import numpy as np
from ai_edge_litert.interpreter import Interpreter, load_delegate

from .camera import Frame
from .detections import Detection, select_people

log = logging.getLogger(__name__)

# Output tensor order of the TFLite detection post-processing op.
_BOXES, _CLASSES, _SCORES = 0, 1, 2


class PersonDetector:
    def __init__(
        self, model: Path, *, delegate: Path | None = None, threads: int = 4, min_score: float = 0.5
    ) -> None:
        self._min_score = min_score
        self.accelerator = "CPU"
        delegates = []
        if delegate is not None:
            try:
                delegates.append(load_delegate(str(delegate)))
                self.accelerator = "NPU"
            except (ValueError, OSError) as error:
                log.warning("Cannot load delegate %s, running on CPU: %s", delegate, error)
        self._interpreter = Interpreter(
            model_path=str(model), experimental_delegates=delegates, num_threads=threads
        )
        self._interpreter.allocate_tensors()
        self._input = self._interpreter.get_input_details()[0]
        self._outputs = self._interpreter.get_output_details()
        _, self._height, self._width, _ = self._input["shape"]
        log.info("Detector ready on %s, input %dx%d", self.accelerator, self._width, self._height)

    def detect(self, frame: Frame) -> tuple[list[Detection], float]:
        """Return the people in a BGR frame and the inference time in milliseconds."""
        rgb = cv2.cvtColor(cv2.resize(frame, (self._width, self._height)), cv2.COLOR_BGR2RGB)
        self._interpreter.set_tensor(self._input["index"], np.expand_dims(rgb, 0))
        started = time.perf_counter()
        self._interpreter.invoke()
        elapsed_ms = (time.perf_counter() - started) * 1000

        def output(i: int) -> np.ndarray:
            return self._interpreter.get_tensor(self._outputs[i]["index"])[0]

        people = select_people(output(_BOXES), output(_CLASSES), output(_SCORES), self._min_score)
        return people, elapsed_ms
