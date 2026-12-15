"""Modbus TCP server that publishes the pump model."""

import asyncio
import logging
from typing import cast

from pymodbus.datastore import ModbusDeviceContext, ModbusSequentialDataBlock, ModbusServerContext
from pymodbus.server import StartAsyncTcpServer

from . import registers as reg
from .pump import Pump

log = logging.getLogger(__name__)

# pymodbus function codes used to address the datastore.
_FC_COILS = 1
_FC_INPUT_REGISTERS = 4


def build_device() -> ModbusDeviceContext:
    """Create the datastore with the pump running."""
    device = ModbusDeviceContext(
        co=ModbusSequentialDataBlock(0, [False] * 16),
        ir=ModbusSequentialDataBlock(0, [0] * 16),
    )
    device.setValues(_FC_COILS, reg.COIL_RUN, [True])
    return device


def sync(pump: Pump, device: ModbusDeviceContext) -> None:
    """Apply coil writes from clients to the model, step it, publish the new values."""
    run, surge = cast(list[bool], device.getValues(_FC_COILS, reg.COIL_RUN, 2))
    pump.running = bool(run)
    if surge:
        pump.start_surge()
        device.setValues(_FC_COILS, reg.COIL_SURGE, [False])

    pump.step()

    device.setValues(
        _FC_INPUT_REGISTERS,
        reg.REG_PRESSURE,
        [
            round(pump.pressure_bar * reg.PRESSURE_SCALE),
            round(pump.flow_m3h * reg.FLOW_SCALE),
            round(pump.motor_temp_c * reg.MOTOR_TEMP_SCALE),
        ],
    )


async def serve(host: str, port: int, period_s: float = 1.0) -> None:
    """Run the Modbus server and the simulation loop until cancelled."""
    device = build_device()
    pump = Pump()

    async def simulate() -> None:
        while True:
            sync(pump, device)
            await asyncio.sleep(period_s)

    log.info("Pump station listening on %s:%d", host, port)
    async with asyncio.TaskGroup() as tasks:
        tasks.create_task(simulate())
        tasks.create_task(
            StartAsyncTcpServer(context=ModbusServerContext(devices=device), address=(host, port))
        )
