"""Modbus TCP client for the pump station."""

import logging
from dataclasses import dataclass
from typing import Protocol

from pymodbus.client import AsyncModbusTcpClient
from pymodbus.exceptions import ModbusException

log = logging.getLogger(__name__)

# Register map of the pump station (see field-sim/field_sim/registers.py).
_COIL_RUN = 0
_COIL_SURGE = 1
_REG_PRESSURE = 0
_PRESSURE_SCALE = 100
_FLOW_SCALE = 10
_MOTOR_TEMP_SCALE = 10


@dataclass(frozen=True)
class PumpReading:
    running: bool
    pressure_bar: float
    flow_m3h: float
    motor_temp_c: float


class PumpStation(Protocol):
    simulated: bool

    async def read(self) -> PumpReading | None:
        """Return the current values, or None while the device is unreachable."""

    async def set_running(self, running: bool) -> None: ...

    async def inject_surge(self) -> None: ...


class ModbusPumpStation:
    def __init__(self, host: str, port: int, *, simulated: bool) -> None:
        self.simulated = simulated
        self._host = host
        self._port = port
        self._connection: AsyncModbusTcpClient | None = None

    @property
    def _client(self) -> AsyncModbusTcpClient:
        # pymodbus binds the client to the running event loop, so create it on first use.
        if self._connection is None:
            self._connection = AsyncModbusTcpClient(
                self._host, port=self._port, timeout=1, retries=0
            )
        return self._connection

    async def read(self) -> PumpReading | None:
        try:
            if not self._client.connected and not await self._client.connect():
                return None
            registers = await self._client.read_input_registers(_REG_PRESSURE, count=3)
            coils = await self._client.read_coils(_COIL_RUN, count=1)
        except (ModbusException, OSError) as error:
            log.warning("Pump station read failed: %s", error)
            return None
        if registers.isError() or coils.isError():
            return None
        pressure, flow, motor_temp = registers.registers
        return PumpReading(
            running=bool(coils.bits[0]),
            pressure_bar=pressure / _PRESSURE_SCALE,
            flow_m3h=flow / _FLOW_SCALE,
            motor_temp_c=motor_temp / _MOTOR_TEMP_SCALE,
        )

    async def set_running(self, running: bool) -> None:
        await self._write_coil(_COIL_RUN, running)

    async def inject_surge(self) -> None:
        await self._write_coil(_COIL_SURGE, True)

    async def _write_coil(self, address: int, value: bool) -> None:
        try:
            await self._client.write_coil(address, value)
        except (ModbusException, OSError) as error:
            log.warning("Pump station write failed: %s", error)
