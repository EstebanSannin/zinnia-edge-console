// Zinnia Edge Console UI.
//
// The page renders state snapshots from a "source" and sends commands back to it.
// The source is a WebSocket to the gateway, or generated data when the page is
// opened with ?mock (see mock.js).

const $ = (selector) => document.querySelector(selector);
const SVG_NS = "http://www.w3.org/2000/svg";

const LED_HEX = {
  off: null, red: "#ff3b3b", green: "#1fe0a0", blue: "#2f8bff",
  yellow: "#ffd21f", cyan: "#22e3ff", magenta: "#ff4fd8", white: "#ffffff",
};
const ALL_COLORS = Object.keys(LED_HEX);
// L1 and L2 have their green channel tied to a power rail (see hardware/leds.py).
const LEDS = [
  { id: 1, role: "Power", colors: ["green", "yellow", "cyan", "white"] },
  { id: 2, role: "3.3 V rail", colors: [] },
  { id: 3, role: "App status", colors: ALL_COLORS },
  { id: 4, role: "Alarm (auto)", colors: ALL_COLORS },
];
const METRICS = [
  { key: "pressure", trend: "pressureTrend", name: "Discharge Pressure", unit: "bar", digits: 1, min: 0, max: 10 },
  { key: "flow", trend: "flowTrend", name: "Flow Rate", unit: "m³/h", digits: 0, min: 0, max: 60 },
  { key: "motorTemp", trend: "motorTrend", name: "Motor Temperature", unit: "°C", digits: 1, min: 25, max: 60 },
];

function liveSource() {
  let socket = null;
  let onState = () => {};
  let onLink = () => {};
  function connect() {
    const scheme = location.protocol === "https:" ? "wss" : "ws";
    socket = new WebSocket(`${scheme}://${location.host}/ws`);
    socket.onopen = () => onLink(true);
    socket.onmessage = (message) => {
      const data = JSON.parse(message.data);
      if (data.error) console.warn("Command rejected:", data.error);
      else onState(data);
    };
    socket.onclose = () => { onLink(false); setTimeout(connect, 1500); };
  }
  return {
    start(stateHandler, linkHandler) { onState = stateHandler; onLink = linkHandler; connect(); },
    send(command) { if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify(command)); },
  };
}

/* ---------- One-time page construction ---------- */

function buildFrontPanel(send) {
  const fins = $("#front-panel .fins");
  for (let i = 0; i < 20; i++) {
    const fin = document.createElementNS(SVG_NS, "rect");
    Object.entries({ x: 50 + i * 28, y: 176, width: 9, height: 22, rx: 2 }).forEach(([k, v]) => fin.setAttribute(k, v));
    fins.append(fin);
  }
  LEDS.forEach((led, i) => {
    const y = 40 + i * 25;
    $("#leds").insertAdjacentHTML("beforeend", `
      <text x="58" y="${y + 11}" class="lbl">L${led.id}</text>
      <rect x="68" y="${y}" width="16" height="16" rx="3" class="led-box"/>
      <rect id="led-${led.id}" x="70.5" y="${y + 2.5}" width="11" height="11" rx="2" class="led-lit"/>`);

    const row = document.createElement("div");
    row.className = "led-row";
    row.innerHTML = `<span class="name">L${led.id}</span><span class="role">${led.role}</span>`;
    if (led.colors.length === 0) {
      row.insertAdjacentHTML("beforeend", `<span class="fixed">Always green</span>`);
    } else {
      const group = document.createElement("div");
      group.className = "swatches";
      group.setAttribute("role", "group");
      group.setAttribute("aria-label", `LED L${led.id} colour`);
      for (const color of led.colors) {
        const button = document.createElement("button");
        button.className = `sw ${color === "off" ? "off" : ""}`;
        button.style.setProperty("--c", LED_HEX[color] ?? "transparent");
        button.title = color;
        button.setAttribute("aria-label", color);
        button.dataset.led = led.id;
        button.dataset.color = color;
        button.onclick = () => send({ type: "led", id: led.id, color });
        group.append(button);
      }
      row.append(group);
    }
    $("#led-controls").append(row);
  });
}

function buildMachine(send, current) {
  $("#machine-tiles").innerHTML = METRICS.map((m) => `
    <div class="tile" id="tile-${m.key}">
      <span>${m.name}</span>
      <b class="v"><span id="val-${m.key}">--</span><small>${m.unit}</small></b>
      <svg class="spark" id="spark-${m.key}" viewBox="0 0 200 34" preserveAspectRatio="none"></svg>
    </div>`).join("");
  $("#pump-btn").onclick = () => send({ type: "pump", run: !current().pump.running });
  $("#surge-btn").onclick = () => send({ type: "surge" });
  $("#alarm-thr").oninput = (event) => send({ type: "threshold", value: Number(event.target.value) });
}

function buildFieldIo(send) {
  $("#dio-list").onclick = (event) => {
    const { dio, mode, contact } = event.target.dataset;
    if (mode) send({ type: "dio-mode", id: Number(dio), mode });
    if (contact) send({ type: "dio-set", id: Number(contact), on: !event.target.classList.contains("on") });
  };
}

/* ---------- Rendering ---------- */

function drawTrend(svg, values, min, max) {
  if (values.length < 2) { svg.innerHTML = ""; return; }
  const { width, height } = svg.viewBox.baseVal;
  const clamp = (v) => Math.min(max, Math.max(min, v));
  const points = values.map((v, i) => {
    const x = (i / (values.length - 1)) * width;
    const y = height - 3 - ((clamp(v) - min) / (max - min)) * (height - 6);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  }).join(" ");
  svg.innerHTML = `<polygon points="0,${height} ${points} ${width},${height}"/><polyline points="${points}"/>`;
}

const formatUptime = (seconds) =>
  [Math.floor(seconds / 3600), Math.floor(seconds / 60) % 60, seconds % 60]
    .map((n) => String(n).padStart(2, "0")).join(":");
const formatNumber = (value, digits) => (value == null ? "--" : value.toFixed(digits));
const escapeHtml = (text) => text.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

function renderHeader(s) {
  $("#version-pill").textContent = `v${s.version}`;
  $("#uptime-pill").textContent = `Uptime ${formatUptime(s.uptime)}`;
  $("#device-id").textContent = s.device;
  $("#os-ver").textContent = s.os;
}

function renderFrontPanel(s) {
  for (const led of LEDS) {
    const hex = LED_HEX[s.leds[led.id]];
    const lamp = $(`#led-${led.id}`);
    lamp.setAttribute("fill", hex ?? "#151d27");
    if (hex) lamp.setAttribute("filter", "url(#glow)"); else lamp.removeAttribute("filter");
    document.querySelectorAll(`.sw[data-led="${led.id}"]`)
      .forEach((button) => button.classList.toggle("on", button.dataset.color === s.leds[led.id]));
  }
  const link = (name) => s.links.find((l) => l.name === name)?.up ?? false;
  $("#eth1").classList.toggle("up", link("ETH1"));
  $("#eth2").classList.toggle("up", link("ETH2"));
  $("#usb-cam").classList.toggle("on", Boolean(s.vision));
}

function renderHealth(s) {
  $("#temp-val").textContent = formatNumber(s.temp, 1);
  drawTrend($("#temp-spark"), s.tempTrend, 25, 50);
  const bar = (id, fraction, text) => {
    $(`#${id}-bar`).style.width = `${Math.min(100, fraction * 100)}%`;
    $(`#${id}-val`).textContent = text;
  };
  bar("cpu", s.cpu / 100, `${Math.round(s.cpu)} %`);
  bar("mem", s.memory.used / s.memory.total, `${s.memory.used} / ${s.memory.total} MB`);
  bar("disk", s.storage.used / s.storage.total, `${s.storage.used} / ${s.storage.total} GB`);
  $("#net-list").innerHTML = s.links.map((link) => `
    <li class="${link.up ? "up" : ""}"><i class="d"></i><b>${link.name}</b>
      <span class="addr">${link.address ?? "No link"}</span>
      <span class="spd">${link.speed ? (link.speed >= 1000 ? `${link.speed / 1000} Gbit/s` : `${link.speed} Mbit/s`) : ""}</span>
    </li>`).join("");
}

function renderMachine(s) {
  const pump = s.pump;
  for (const m of METRICS) {
    $(`#val-${m.key}`).textContent = formatNumber(pump[m.key], m.digits);
    drawTrend($(`#spark-${m.key}`), pump[m.trend], m.min, m.max);
  }
  $("#tile-pressure").classList.toggle("hot", pump.alarm);
  $("#spark-pressure").classList.toggle("hot", pump.alarm);
  const card = $("#card-machine");
  card.classList.toggle("alarm", pump.alarm);
  card.classList.toggle("offline", !pump.online);

  const [label, style] = !pump.online ? ["Offline", "stopped"]
    : pump.alarm ? ["Alarm", "alarm"]
    : pump.running ? ["Running", ""] : ["Stopped", "stopped"];
  const state = $("#pump-state");
  state.className = `state ${style}`;
  state.lastElementChild.textContent = label;

  const button = $("#pump-btn");
  button.textContent = pump.running ? "Stop Pump" : "Start Pump";
  button.classList.toggle("ghost", pump.running);
  $("#surge-btn").hidden = !pump.simulated;
  const source = $("#machine-source");
  source.textContent = pump.simulated ? "Simulated" : "Live";
  source.className = `tag ${pump.simulated ? "sim" : "live"}`;
  $("#alarm-thr-val").textContent = `${pump.threshold.toFixed(1)} bar`;
  if (document.activeElement !== $("#alarm-thr")) $("#alarm-thr").value = pump.threshold;
}

function renderFieldIo(s) {
  $("#dio-list").innerHTML = s.dio.map((ch) => `
    <div class="dio-row">
      <span class="n">DIO${ch.id}</span>
      <span class="seg">
        <button class="${ch.mode === "in" ? "on" : ""}" data-dio="${ch.id}" data-mode="in">Input</button>
        <button class="${ch.mode === "out" ? "on" : ""}" data-dio="${ch.id}" data-mode="out">Output</button>
      </span>
      <span class="desc">${escapeHtml(ch.label)}</span>
      ${ch.mode === "out"
        ? `<button class="switch ${ch.active ? "on" : ""}" role="switch" aria-checked="${ch.active}" aria-label="DO${ch.id} contact" data-contact="${ch.id}"></button>`
        : `<span class="lamp ${ch.active ? "hi" : ""}"><i></i>${ch.active ? "High" : "Low"}</span>`}
    </div>`).join("");
}

function renderVision(s) {
  document.body.dataset.version = s.vision ? "2" : "1";
  if (!s.vision) return;
  const v = s.vision;
  $("#v-count").textContent = v.people;
  $("#v-ms").innerHTML = `${formatNumber(v.inferenceMs, 0)}<small> ms</small>`;
  $("#v-fps").innerHTML = `${formatNumber(v.fps, 0)}<small> fps</small>`;
  $("#accel-tag").textContent = v.accelerator;
  const badge = $("#feed-badge");
  badge.textContent = v.people ? "Person in Zone" : "Zone Clear";
  badge.classList.toggle("alert", v.people > 0);
  $("#card-vision").classList.toggle("alarm", v.people > 0);
  drawFeed(v);
}

// Placeholder scene until the camera stream is wired in.
function drawFeed(v) {
  const canvas = $("#feed");
  const g = canvas.getContext("2d");
  const W = canvas.width, H = canvas.height;
  g.fillStyle = "#1b232d"; g.fillRect(0, 0, W, H);
  g.fillStyle = "#141a22"; g.fillRect(0, H * 0.72, W, H * 0.28);
  for (const box of v.boxes) {
    const x = box.x * W, y = box.y * H, w = box.w * W, h = box.h * H;
    g.fillStyle = "#55606e";
    g.beginPath(); g.arc(x + w / 2, y + h * 0.14, w * 0.2, 0, 2 * Math.PI); g.fill();
    g.fillRect(x + w * 0.2, y + h * 0.27, w * 0.6, h * 0.7);
    g.strokeStyle = "#ffc107"; g.lineWidth = 3; g.strokeRect(x, y, w, h);
    const text = `${box.label} ${(box.score * 100).toFixed(0)}%`;
    g.font = "600 14px Inter, sans-serif";
    g.fillStyle = "#ffc107"; g.fillRect(x - 1.5, y - 22, g.measureText(text).width + 12, 22);
    g.fillStyle = "#00172e"; g.fillText(text, x + 5, y - 6);
  }
}

function renderEvents(s) {
  $("#event-list").innerHTML = s.events.map((event) => `
    <li class="${event.level}"><i class="d"></i>
      <time>${new Date(event.time).toLocaleTimeString("en-GB")}</time>
      <span>${escapeHtml(event.text)}</span>
    </li>`).join("");
}

function renderLink(connected) {
  const pill = $("#link-pill");
  pill.classList.toggle("ok", connected);
  pill.lastElementChild.textContent = connected ? "Gateway Connected" : "Reconnecting";
}

/* ---------- Start ---------- */

async function main() {
  const mock = new URLSearchParams(location.search).has("mock");
  const source = mock ? (await import("./mock.js")).mockSource() : liveSource();
  let state = null;

  buildFrontPanel(source.send);
  buildMachine(source.send, () => state);
  buildFieldIo(source.send);

  source.start((snapshot) => {
    state = snapshot;
    renderHeader(state);
    renderFrontPanel(state);
    renderHealth(state);
    renderMachine(state);
    renderFieldIo(state);
    renderVision(state);
    renderEvents(state);
  }, renderLink);
}

main();
