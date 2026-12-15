"""First-order model of a small pump station. Pure logic, no I/O."""

import random
from dataclasses import dataclass, field

NOMINAL_PRESSURE_BAR = 5.2
SURGE_PRESSURE_BAR = 8.6
IDLE_PRESSURE_BAR = 0.3
NOMINAL_FLOW_M3H = 42.0
RUNNING_MOTOR_TEMP_C = 48.0
AMBIENT_TEMP_C = 31.0
SURGE_STEPS = 15


@dataclass
class Pump:
    """Pump state advanced one step at a time by `step()`."""

    running: bool = True
    pressure_bar: float = NOMINAL_PRESSURE_BAR
    flow_m3h: float = NOMINAL_FLOW_M3H
    motor_temp_c: float = RUNNING_MOTOR_TEMP_C
    surge_steps_left: int = 0
    rng: random.Random = field(default_factory=random.Random, repr=False)

    def start_surge(self) -> None:
        """Push the discharge pressure up for a few steps, as a closing valve would."""
        self.surge_steps_left = SURGE_STEPS

    def step(self) -> None:
        """Move every value a fraction of the way to its target and add sensor noise."""
        surging = self.running and self.surge_steps_left > 0
        if self.surge_steps_left > 0:
            self.surge_steps_left -= 1

        if not self.running:
            pressure_target = IDLE_PRESSURE_BAR
        elif surging:
            pressure_target = SURGE_PRESSURE_BAR
        else:
            pressure_target = NOMINAL_PRESSURE_BAR
        flow_target = NOMINAL_FLOW_M3H if self.running else 0.0
        temp_target = RUNNING_MOTOR_TEMP_C if self.running else AMBIENT_TEMP_C

        self.pressure_bar += (pressure_target - self.pressure_bar) * 0.25 + self._noise(0.06)
        self.flow_m3h += (flow_target - self.flow_m3h) * 0.25 + self._noise(0.4)
        # The motor has far more thermal mass than the water column has inertia.
        self.motor_temp_c += (temp_target - self.motor_temp_c) * 0.04 + self._noise(0.1)

        self.pressure_bar = max(0.0, self.pressure_bar)
        self.flow_m3h = max(0.0, self.flow_m3h)

    def _noise(self, amplitude: float) -> float:
        return self.rng.uniform(-amplitude, amplitude)
