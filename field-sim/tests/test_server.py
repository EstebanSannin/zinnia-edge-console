import asyncio
import contextlib
import socket

from pymodbus.client import AsyncModbusTcpClient

from field_sim import registers as reg
from field_sim.pump import Pump
from field_sim.server import build_device, serve, sync


def test_sync_publishes_scaled_values() -> None:
    device = build_device()
    pump = Pump(pressure_bar=5.0, flow_m3h=40.0, motor_temp_c=45.0)
    sync(pump, device)
    pressure, flow, temp = device.getValues(4, reg.REG_PRESSURE, 3)
    assert abs(pressure / reg.PRESSURE_SCALE - pump.pressure_bar) < 0.01
    assert abs(flow / reg.FLOW_SCALE - pump.flow_m3h) < 0.1
    assert abs(temp / reg.MOTOR_TEMP_SCALE - pump.motor_temp_c) < 0.1


def test_surge_coil_clears_itself() -> None:
    device = build_device()
    pump = Pump()
    device.setValues(1, reg.COIL_SURGE, [True])
    sync(pump, device)
    assert pump.surge_steps_left > 0
    assert device.getValues(1, reg.COIL_SURGE, 1) == [False]


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


async def test_client_can_read_and_stop_the_pump() -> None:
    port = _free_port()
    server = asyncio.create_task(serve("127.0.0.1", port, period_s=0.02))
    client = AsyncModbusTcpClient("127.0.0.1", port=port)
    try:
        for _ in range(50):
            if await client.connect():
                break
            await asyncio.sleep(0.05)
        await asyncio.sleep(0.1)

        result = await client.read_input_registers(reg.REG_PRESSURE, count=3)
        assert 4.0 < result.registers[0] / reg.PRESSURE_SCALE < 6.5

        await client.write_coil(reg.COIL_RUN, False)
        await asyncio.sleep(1.0)
        result = await client.read_input_registers(reg.REG_PRESSURE, count=3)
        assert result.registers[0] / reg.PRESSURE_SCALE < 1.5
    finally:
        client.close()
        server.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await server
