import random

from field_sim.pump import (
    IDLE_PRESSURE_BAR,
    NOMINAL_PRESSURE_BAR,
    SURGE_PRESSURE_BAR,
    SURGE_STEPS,
    Pump,
)


def make_pump() -> Pump:
    return Pump(rng=random.Random(1))


def run(pump: Pump, steps: int) -> None:
    for _ in range(steps):
        pump.step()


def test_stays_near_nominal_when_running() -> None:
    pump = make_pump()
    run(pump, 50)
    assert abs(pump.pressure_bar - NOMINAL_PRESSURE_BAR) < 0.5


def test_stopping_drops_pressure_and_flow() -> None:
    pump = make_pump()
    pump.running = False
    run(pump, 40)
    assert pump.pressure_bar < IDLE_PRESSURE_BAR + 0.5
    assert pump.flow_m3h < 2.0


def test_surge_raises_pressure_then_recovers() -> None:
    pump = make_pump()
    pump.start_surge()
    peak = 0.0
    for _ in range(SURGE_STEPS):
        pump.step()
        peak = max(peak, pump.pressure_bar)
    assert peak > NOMINAL_PRESSURE_BAR + 2.0
    assert peak < SURGE_PRESSURE_BAR + 0.5

    run(pump, 40)
    assert abs(pump.pressure_bar - NOMINAL_PRESSURE_BAR) < 0.5


def test_surge_has_no_effect_when_stopped() -> None:
    pump = make_pump()
    pump.running = False
    pump.start_surge()
    run(pump, 20)
    assert pump.pressure_bar < 1.5
