import pytest

from edge_console.hardware.dio import DigitalIo, Mode


class RecordingDio(DigitalIo):
    def __init__(self) -> None:
        self.calls: list[tuple[int, bool, bool]] = []
        super().__init__()

    def _drive(self, channel: int, *, input_enabled: bool, contact_closed: bool) -> None:
        self.calls.append((channel, input_enabled, contact_closed))

    def _read_input(self, channel: int) -> bool:
        return channel == 2


def test_channels_start_as_inputs_with_open_contacts() -> None:
    dio = RecordingDio()
    assert dio.calls == [(1, True, False), (2, True, False), (3, True, False)]


def test_output_mode_disables_the_input_path() -> None:
    dio = RecordingDio()
    dio.set_mode(1, Mode.OUTPUT)
    dio.set_output(1, True)
    assert dio.calls[-2:] == [(1, False, False), (1, False, True)]
    assert dio.is_active(1)


def test_switching_back_to_input_opens_the_contact() -> None:
    dio = RecordingDio()
    dio.set_mode(1, Mode.OUTPUT)
    dio.set_output(1, True)
    dio.set_mode(1, Mode.INPUT)
    assert dio.calls[-1] == (1, True, False)


def test_input_reads_the_field_signal() -> None:
    dio = RecordingDio()
    assert dio.is_active(2)
    assert not dio.is_active(3)


def test_an_input_cannot_be_driven() -> None:
    with pytest.raises(ValueError, match="configured as an input"):
        RecordingDio().set_output(2, True)
