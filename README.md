# Zinnia Edge Console

A web console for the [Toradex Zinnia Gateway](https://www.toradex.com/gateway/zinnia)
running Torizon OS. The gateway has no display, so the application serves a
dashboard that shows what the box is doing and lets you drive its hardware from
a browser.

![Zinnia Edge Console 2.0.0 with the camera view](docs/console-2.0.0.png)

It is a demo application: small enough to read in one sitting, and structured
the way a real gateway application would be.

## What it does

- **Front panel**: mirrors the status LEDs and lets you set their colour.
- **Gateway health**: board temperature, CPU, memory, storage and network links.
- **Pump station**: reads pressure, flow and motor temperature from a field
  device over Modbus TCP, with start/stop and a pressure alarm threshold.
- **Field I/O**: the three isolated digital channels, each usable as an input
  or as a contact output.
- **Vision safety zone**: detects people in the view of a USB camera, on the
  gateway's NPU, and shows the video with a box around each person.
- **Alarm rule**: when the pressure is above the threshold, or a person is in
  the camera view, LED L4 turns red and the contact on DIO1 closes. Both return
  to their previous state when the cause is gone.

The pump station is simulated by a second container. It speaks real Modbus TCP,
so the console code is the same as for a physical device, and the UI marks it
as simulated. Everything else on the gateway is real hardware.

## Services

| Service | Path | Role |
| --- | --- | --- |
| `console` | [`console/`](console) | FastAPI backend, hardware access, alarm rule, serves the UI |
| `field-sim` | [`field-sim/`](field-sim) | Pump model published as a Modbus TCP server |
| `vision` | [`vision/`](vision) | Camera capture, person detection on the NPU (LiteRT), annotated MJPEG stream |
| UI | [`frontend/`](frontend) | Plain HTML, CSS and JavaScript, no build step |

The browser receives a full state snapshot over a WebSocket once per second and
sends commands back on the same connection. The console polls the vision
service five times per second and relays its video stream, so the browser only
talks to one address.

Version 1.0.0 (tag `v1.0.0`) has no vision service. Deploying 2.0.0 over it adds
the camera, which makes a visible over-the-air update.

## Run it on a laptop

No gateway needed; the hardware is mocked and the pump simulator runs as usual.
The vision service is left out because it needs a camera.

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
- The NPU driver loaded (`/dev/galcore` exists). Without it the vision service
  falls back to the CPU.
- A USB camera (UVC) for the vision service. Any `/dev/video` number works;
  the service looks for the first USB capture device.
- Nothing wired to the terminal block is needed.

Build the images for arm64, push them to a registry the gateway can reach, and
start the stack:

```sh
export REGISTRY=<your-registry> TAG=2.0.0
docker compose build
docker compose push
```

On the gateway, or as a package in Torizon Cloud, deploy `docker-compose.yml`
with the same `REGISTRY` and `TAG`. Then open `http://<gateway-address>:8080`.

Ready-made packages for the published images are in [`deploy/`](deploy), one
compose file per release.

### Container permissions

The console runs as an unprivileged user. `docker-compose.yml` grants it only
what it uses:

| Access | Why |
| --- | --- |
| `/sys/devices/platform/leds` (bind mount) | LED brightness files |
| `/dev/gpiochip0..4` | Digital I/O enable and read-back lines |
| groups `video` (44) and `gpio` (49) | Owners of those nodes on Torizon OS |
| host network | Reports the state of the gateway's own network interfaces |

The vision service gets read/write access to V4L2 device nodes (character major
81), the NPU driver node `/dev/galcore` (major 199) and the `video` group. Its
base image, `torizon/tensorflow-lite-imx8`, contains NXP's NPU libraries; setting
`ACCEPT_FSL_EULA=1` in the compose file accepts the NXP EULA.

### Playing a recorded clip

To run the detection on a video file instead of the camera, mount the file into
the `vision` container and point `VIDEO_SOURCE` at it:

```yaml
  vision:
    environment:
      VIDEO_SOURCE: /media/clip.mp4
    volumes:
      - ./clip.mp4:/media/clip.mp4:ro
```

The clip plays in a loop and the UI labels the view as recorded.

## Hardware notes

- **LEDs**: L3 and L4 are full RGB. On L1 only red and blue are controllable,
  and L2 has no controllable channel; their green channels show power rails and
  are always on. The console only offers the colours each LED can show.
- **Digital I/O**: each channel has an opto-isolated input path and a
  solid-state relay output path. The console enables one path at a time.
  Outputs are contacts, not voltage sources: 100 mA maximum.
- **Temperature**: the value shown is the carrier-board sensor (TMP1075), not
  the SoC junction temperature.
- **Detection**: SSD MobileNet V1 (quantized, COCO). Measured on the gateway:
  about 10 ms per frame on the NPU, about 55 ms on the four Cortex-A53 cores.
  The first inference after start takes several seconds while the NPU driver
  compiles the model.

## Development

Each service is a Python 3.12 project managed with [uv](https://docs.astral.sh/uv/).

```sh
cd console        # or field-sim, vision
uv sync
uv run pytest
uv run ruff check . && uv run ruff format --check .
uv run mypy edge_console   # or field_sim, vision_service
```

Hardware access sits behind small interfaces in `console/edge_console/hardware/`,
each with a mock implementation, so the tests and the laptop setup need no
gateway.

## Licence

[MIT](LICENSE)
