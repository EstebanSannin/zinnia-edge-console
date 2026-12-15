import pytest

from edge_console.commands import command_adapter
from edge_console.engine import Engine
from edge_console.hardware.dio import MockDigitalIo, Mode
from edge_console.hardware.leds import Color, MockLeds
from edge_console.hardware.system import MockSystemMonitor
from edge_console.machine import PumpReading
from edge_console.vision import VisionReading


class FakePump:
    simulated = True

    def __init__(self) -> None:
        self.online = True
        self.running = True
        self.pressure_bar = 5.2
        self.surges = 0

    async def read(self) -> PumpReading | None:
        if not self.online:
            return None
        return PumpReading(self.running, self.pressure_bar, 42.0, 48.0)

    async def set_running(self, running: bool) -> None:
        self.running = running

    async def inject_surge(self) -> None:
        self.surges += 1


class FakeCamera:
    def __init__(self) -> None:
        self.people: int | None = 0  # None: no video

    async def read(self) -> VisionReading | None:
        if self.people is None:
            return None
        return VisionReading(self.people, 54.0, 12.0, "CPU", recorded=False)


class Rig:
    def __init__(self) -> None:
        self.leds = MockLeds()
        self.dio = MockDigitalIo()
        self.pump = FakePump()
        self.camera = FakeCamera()
        self.engine = Engine(
            version="1.0.0",
            leds=self.leds,
            dio=self.dio,
            system=MockSystemMonitor(),
            pump=self.pump,
            vision=self.camera,
        )

    async def send(self, **command: object) -> None:
        await self.engine.handle(command_adapter.validate_python(command))

    def event_texts(self) -> list[str]:
        return [event["text"] for event in self.engine.snapshot()["events"]]


@pytest.fixture
def rig() -> Rig:
    return Rig()


async def test_normal_pressure_raises_no_alarm(rig: Rig) -> None:
    await rig.engine.tick()
    assert rig.engine.snapshot()["pump"]["alarm"] is False
    assert rig.leds.get(4) is Color.OFF
    assert not rig.dio.is_active(1)


async def test_overpressure_turns_led_red_and_closes_the_output(rig: Rig) -> None:
    rig.pump.pressure_bar = 8.4
    await rig.engine.tick()
    assert rig.engine.snapshot()["pump"]["alarm"] is True
    assert rig.leds.get(4) is Color.RED
    assert rig.dio.is_active(1)
    assert "Pressure 8.4 bar above threshold 7.5 bar" in rig.event_texts()


async def test_alarm_clears_and_restores_the_users_choice(rig: Rig) -> None:
    await rig.send(type="led", id=4, color="green")
    rig.pump.pressure_bar = 8.4
    await rig.engine.tick()
    assert rig.leds.get(4) is Color.RED

    rig.pump.pressure_bar = 5.0
    await rig.engine.tick()
    assert rig.leds.get(4) is Color.GREEN
    assert not rig.dio.is_active(1)
    assert rig.event_texts()[0] == "Pressure back to normal"


async def test_user_cannot_override_the_led_during_an_alarm(rig: Rig) -> None:
    rig.pump.pressure_bar = 8.4
    await rig.engine.tick()
    await rig.send(type="led", id=4, color="blue")
    assert rig.leds.get(4) is Color.RED


async def test_lowering_the_threshold_raises_the_alarm_at_once(rig: Rig) -> None:
    await rig.engine.tick()
    await rig.send(type="threshold", value=4.5)
    assert rig.engine.snapshot()["pump"]["alarm"] is True


async def test_alarm_leaves_the_output_alone_when_dio1_is_an_input(rig: Rig) -> None:
    await rig.send(**{"type": "dio-mode", "id": 1, "mode": "in"})
    rig.pump.pressure_bar = 8.4
    await rig.engine.tick()
    assert rig.dio.mode(1) is Mode.INPUT
    assert rig.leds.get(4) is Color.RED


async def test_pump_commands_reach_the_station(rig: Rig) -> None:
    await rig.send(type="pump", run=False)
    await rig.send(type="surge")
    assert rig.pump.running is False
    assert rig.pump.surges == 1


async def test_lost_link_is_reported_and_clears_the_alarm(rig: Rig) -> None:
    rig.pump.pressure_bar = 8.4
    await rig.engine.tick()
    rig.pump.online = False
    await rig.engine.tick()
    snapshot = rig.engine.snapshot()
    assert snapshot["pump"]["online"] is False
    assert snapshot["pump"]["alarm"] is False
    assert "Modbus link to Pump Station 01 lost" in rig.event_texts()


async def test_unsupported_led_colour_is_rejected(rig: Rig) -> None:
    with pytest.raises(ValueError, match="cannot show"):
        await rig.send(type="led", id=1, color="red")


async def test_person_in_view_raises_the_alarm_outputs(rig: Rig) -> None:
    rig.camera.people = 1
    assert await rig.engine.poll_vision() is True
    assert rig.leds.get(4) is Color.RED
    assert rig.dio.is_active(1)
    assert rig.event_texts()[0] == "Person detected in zone"
    assert rig.engine.snapshot()["vision"]["people"] == 1


async def test_outputs_clear_when_the_person_leaves(rig: Rig) -> None:
    rig.camera.people = 1
    await rig.engine.poll_vision()
    rig.camera.people = 0
    assert await rig.engine.poll_vision() is True
    assert rig.leds.get(4) is Color.OFF
    assert not rig.dio.is_active(1)
    assert rig.event_texts()[0] == "Zone clear"


async def test_unchanged_view_reports_no_change(rig: Rig) -> None:
    assert await rig.engine.poll_vision() is False
    assert rig.event_texts() == ["Application v1.0.0 started"]


async def test_person_keeps_the_led_red_after_the_pressure_alarm_clears(rig: Rig) -> None:
    rig.camera.people = 1
    await rig.engine.poll_vision()
    rig.pump.pressure_bar = 8.4
    await rig.engine.tick()
    rig.pump.pressure_bar = 5.0
    await rig.engine.tick()
    assert rig.leds.get(4) is Color.RED


async def test_lost_video_counts_as_nobody_in_view(rig: Rig) -> None:
    rig.camera.people = 1
    await rig.engine.poll_vision()
    rig.camera.people = None
    await rig.engine.poll_vision()
    assert rig.leds.get(4) is Color.OFF
    assert rig.engine.snapshot()["vision"]["online"] is False


async def test_snapshot_has_no_vision_without_a_camera_service() -> None:
    engine = Engine(
        version="1.0.0",
        leds=MockLeds(),
        dio=MockDigitalIo(),
        system=MockSystemMonitor(),
        pump=FakePump(),
    )
    assert await engine.poll_vision() is False
    assert engine.snapshot()["vision"] is None
