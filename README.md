# Zinnia Edge Console

A web console for the [Toradex Zinnia Gateway](https://www.toradex.com/gateway/zinnia)
running Torizon OS. The gateway has no display, so the application serves a
dashboard that shows what the box is doing and lets you drive its hardware from
a browser.

It is a demo application: small enough to read in one sitting, and structured
the way a real gateway application would be.

## What it does

- **Front panel**: mirrors the status LEDs and lets you set their colour.
- **Gateway health**: board temperature, CPU, memory, storage and network links.
- **Pump station**: reads pressure, flow and motor temperature from a field
  device over Modbus TCP, with start/stop and a pressure alarm threshold.
- **Field I/O**: the three isolated digital channels, each usable as an input
  or as a contact output.
- **Alarm rule**: when the pressure is above the threshold, LED L4 turns red
  and the contact on DIO1 closes. Both return to their previous state when the
  alarm clears.

The pump station is simulated by a second container. It speaks real Modbus TCP,
so the console code is the same as for a physical device, and the UI marks it
as simulated. Everything else on the gateway is real hardware.

## Services

| Service | Path | Role |
| --- | --- | --- |
| `console` | [`console/`](console) | FastAPI backend, hardware access, alarm rule, serves the UI |
| `field-sim` | [`field-sim/`](field-sim) | Pump model published as a Modbus TCP server |
| UI | [`frontend/`](frontend) | Plain HTML, CSS and JavaScript, no build step |

The browser receives a full state snapshot over a WebSocket once per second and
sends commands back on the same connection.

## Run it on a laptop

No gateway needed; the hardware is mocked and the pump simulator runs as usual.

```sh
docker compose -f docker-compose.dev.yml up --build
```

Open <http://localhost:8080>.

To look at the UI alone, serve `frontend/` with any static web server and add
`?mock` to the URL. The page then runs on generated data.

## Run it on a Zinnia Gateway

Requirements:

- Torizon OS 7 booted with the Zinnia device tree
  (`cat /proc/device-tree/model` ends in `on Zinnia`). The device tree provides
  the LED devices and the named GPIO lines the console looks for.
- Nothing wired to the terminal block is needed.

Build the images for arm64, push them to a registry the gateway can reach, and
start the stack:

```sh
export REGISTRY=<your-registry> TAG=1.0.0
docker compose build
docker compose push
```

On the gateway, or as a package in Torizon Cloud, deploy `docker-compose.yml`
with the same `REGISTRY` and `TAG`. Then open `http://<gateway-address>:8080`.

### Container permissions

The console runs as an unprivileged user. `docker-compose.yml` grants it only
what it uses:

| Access | Why |
| --- | --- |
| `/sys/devices/platform/leds` (bind mount) | LED brightness files |
| `/dev/gpiochip0..4` | Digital I/O enable and read-back lines |
| groups `video` (44) and `gpio` (49) | Owners of those nodes on Torizon OS |
| host network | Reports the state of the gateway's own network interfaces |

## Hardware notes

- **LEDs**: L3 and L4 are full RGB. On L1 only red and blue are controllable,
  and L2 has no controllable channel; their green channels show power rails and
  are always on. The console only offers the colours each LED can show.
- **Digital I/O**: each channel has an opto-isolated input path and a
  solid-state relay output path. The console enables one path at a time.
  Outputs are contacts, not voltage sources: 100 mA maximum.
- **Temperature**: the value shown is the carrier-board sensor (TMP1075), not
  the SoC junction temperature.

## Development

Each service is a Python 3.12 project managed with [uv](https://docs.astral.sh/uv/).

```sh
cd console        # or field-sim
uv sync
uv run pytest
uv run ruff check . && uv run ruff format --check .
uv run mypy edge_console   # or field_sim
```

Hardware access sits behind small interfaces in `console/edge_console/hardware/`,
each with a mock implementation, so the tests and the laptop setup need no
gateway.

## Licence

[MIT](LICENSE)
