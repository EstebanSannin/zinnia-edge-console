// Generated data with the same shape as the gateway's state snapshots.
// Open the page with ?mock to design or demo the UI without a gateway.

const TREND = 60;
const noise = (amplitude) => (Math.random() - 0.5) * 2 * amplitude;

export function mockSource() {
  const started = Date.now();
  const trend = (value) => Array(TREND).fill(value);
  const push = (list, value) => { list.push(value); list.shift(); };

  let version = 1;
  let surge = 0;
  let idleLed4 = "off";
  let idleOutput1 = false;
  let personSteps = 0;
  let onState = () => {};

  const s = {
    version: "1.0.0", device: "zinnia-mock", os: "mock", uptime: 0,
    leds: { 1: "green", 2: "green", 3: "blue", 4: "off" },
    temp: 34.1, tempTrend: trend(34.1), cpu: 12,
    memory: { used: 610, total: 3926 }, storage: { used: 0.9, total: 29.5 },
    links: [
      { name: "ETH1", up: true, address: "192.0.2.10", speed: 1000 },
      { name: "ETH2", up: false, address: null, speed: null },
      { name: "Wi-Fi", up: false, address: null, speed: null },
    ],
    pump: {
      online: true, simulated: true, running: true, alarm: false, threshold: 7.5,
      pressure: 5.2, flow: 42, motorTemp: 48,
      pressureTrend: trend(5.2), flowTrend: trend(42), motorTrend: trend(48),
    },
    dio: [
      { id: 1, mode: "out", active: false, label: "Alarm beacon" },
      { id: 2, mode: "in", active: false, label: "Door switch" },
      { id: 3, mode: "in", active: true, label: "Emergency stop" },
    ],
    vision: null,
    events: [],
  };

  const log = (level, text) => {
    s.events.unshift({ time: new Date().toISOString(), level, text });
    s.events.length = Math.min(s.events.length, 50);
  };
  log("ok", "Application v1.0.0 started");
  log("ok", "Modbus link to Pump Station 01 established");

  function step() {
    s.uptime = 3600 + Math.floor((Date.now() - started) / 1000);
    s.temp += noise(0.08) + (34.2 - s.temp) * 0.05;
    push(s.tempTrend, s.temp);
    s.cpu = Math.max(3, s.cpu + noise(4) + ((version === 2 ? 38 : 12) - s.cpu) * 0.2);

    const pump = s.pump;
    const target = !pump.running ? 0.3 : surge > 0 ? 8.6 : 5.2;
    if (surge > 0) surge--;
    pump.pressure = Math.max(0, pump.pressure + (target - pump.pressure) * 0.25 + noise(0.06));
    pump.flow = Math.max(0, pump.flow + ((pump.running ? 42 : 0) - pump.flow) * 0.25 + noise(0.4));
    pump.motorTemp += ((pump.running ? 48 : 31) - pump.motorTemp) * 0.04 + noise(0.1);
    push(pump.pressureTrend, pump.pressure);
    push(pump.flowTrend, pump.flow);
    push(pump.motorTrend, pump.motorTemp);

    const alarm = pump.pressure > pump.threshold;
    if (alarm !== pump.alarm) {
      pump.alarm = alarm;
      if (alarm) log("danger", `Pressure ${pump.pressure.toFixed(1)} bar above threshold ${pump.threshold.toFixed(1)} bar`);
      else log("ok", "Pressure back to normal");
    }

    if (version === 2) {
      // There is no video in mock mode; only the numbers and the alarm reaction.
      const present = personSteps > 0;
      if (present) personSteps--;
      const before = s.vision?.people ?? 0;
      s.vision = {
        online: true, stream: null, recorded: false, accelerator: "CPU",
        people: present ? 1 : 0, inferenceMs: 54 + noise(3), fps: 12 + noise(1),
      };
      if (s.vision.people !== before) log(present ? "warn" : "ok", present ? "Person detected in zone" : "Zone clear");
    } else {
      s.vision = null;
    }

    const danger = pump.alarm || (s.vision?.people ?? 0) > 0;
    s.leds[4] = danger ? "red" : idleLed4;
    if (s.dio[0].mode === "out") s.dio[0].active = danger || idleOutput1;
    onState(s);
  }

  function send(command) {
    switch (command.type) {
      case "led":
        if (command.id === 4) idleLed4 = command.color; else s.leds[command.id] = command.color;
        log("info", `LED L${command.id} set to ${command.color}`);
        break;
      case "pump":
        s.pump.running = command.run;
        log(command.run ? "ok" : "warn", `Pump ${command.run ? "started" : "stopped"} from console`);
        break;
      case "surge":
        surge = 8;
        log("info", "Pressure surge injected into the simulation");
        break;
      case "threshold":
        s.pump.threshold = command.value;
        break;
      case "dio-mode": {
        const channel = s.dio[command.id - 1];
        channel.mode = command.mode;
        channel.active = false;
        if (command.id === 1) idleOutput1 = false;
        break;
      }
      case "dio-set":
        if (command.id === 1) idleOutput1 = command.on;
        s.dio[command.id - 1].active = command.on;
        log("info", `DO${command.id} ${command.on ? "closed" : "opened"}`);
        break;
    }
    step();
  }

  function showVersionSwitch() {
    const bar = document.querySelector("#mock-bar");
    bar.hidden = false;
    bar.onclick = (event) => {
      if (event.target.id === "mock-person") { personSteps = 6; step(); return; }
      const chosen = Number(event.target.dataset.mockVersion);
      if (!chosen) return;
      version = chosen;
      s.version = `${chosen}.0.0`;
      bar.querySelectorAll("[data-mock-version]").forEach((b) => b.classList.toggle("on", b === event.target));
      log("ok", `Update installed: application v${s.version}`);
      step();
    };
  }

  return {
    start(stateHandler, linkHandler) {
      onState = stateHandler;
      linkHandler(true);
      showVersionSwitch();
      step();
      setInterval(step, 1000);
    },
    send,
  };
}
