from pathlib import Path

from fastapi.testclient import TestClient

from edge_console.config import Settings
from edge_console.web import create_app


def make_client(tmp_path: Path) -> TestClient:
    settings = Settings(
        version="1.0.0",
        hardware="mock",
        port=0,
        static_dir=tmp_path / "missing",
        os_release=tmp_path / "os-release",
        pump_host="127.0.0.1",
        pump_port=1,  # nothing listens here: the pump shows as offline
        pump_simulated=True,
        vision_url=None,
    )
    return TestClient(create_app(settings))


def test_state_endpoint_returns_a_snapshot(tmp_path: Path) -> None:
    with make_client(tmp_path) as client:
        state = client.get("/api/state").json()
    assert state["version"] == "1.0.0"
    assert state["leds"]["2"] == "green"
    assert [channel["id"] for channel in state["dio"]] == [1, 2, 3]


def test_camera_endpoint_is_absent_without_a_camera_service(tmp_path: Path) -> None:
    with make_client(tmp_path) as client:
        assert client.get("/api/camera").status_code == 404


def test_websocket_applies_commands_and_rejects_bad_ones(tmp_path: Path) -> None:
    with make_client(tmp_path) as client, client.websocket_connect("/ws") as ws:
        assert ws.receive_json()["leds"]["3"] == "blue"

        ws.send_json({"type": "led", "id": 3, "color": "magenta"})
        assert ws.receive_json()["leds"]["3"] == "magenta"

        ws.send_json({"type": "led", "id": 2, "color": "red"})
        assert "cannot show" in ws.receive_json()["error"]

        ws.send_json({"type": "threshold", "value": 99})
        assert "error" in ws.receive_json()
