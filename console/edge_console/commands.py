"""Commands the web UI can send over the WebSocket."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, TypeAdapter

from .hardware.dio import Mode
from .hardware.leds import Color

THRESHOLD_MIN_BAR = 4.0
THRESHOLD_MAX_BAR = 10.0


class SetLed(BaseModel):
    type: Literal["led"]
    id: int
    color: Color


class SetPumpRunning(BaseModel):
    type: Literal["pump"]
    run: bool


class InjectSurge(BaseModel):
    type: Literal["surge"]


class SetThreshold(BaseModel):
    type: Literal["threshold"]
    value: float = Field(ge=THRESHOLD_MIN_BAR, le=THRESHOLD_MAX_BAR)


class SetDioMode(BaseModel):
    type: Literal["dio-mode"]
    id: int
    mode: Mode


class SetDioOutput(BaseModel):
    type: Literal["dio-set"]
    id: int
    on: bool


Command = Annotated[
    SetLed | SetPumpRunning | InjectSurge | SetThreshold | SetDioMode | SetDioOutput,
    Field(discriminator="type"),
]
command_adapter: TypeAdapter[Command] = TypeAdapter(Command)
