"use strict";
// PiEBV web GUI. Talks to piebv_gui.py (same origin) over a small JSON API; every value
// shown comes from the board's own replies to its SCPI queries (realized values, whole PIO
// cycles), never from local math on the requested values.

const $ = (id) => document.getElementById(id);
const SVGNS = "http://www.w3.org/2000/svg";

// ---------------------------------------------------------------- field metadata
// The keys are the GUI server's setting names; scpi is the board's command header.
const META = {
  FREQ: { group: "timing", label: "Pair rate", kind: "hz", scpi: ":FREQ", help: "pulse pairs per second" },
  WIDTH: { group: "timing", label: "Pulse width", kind: "ns", scpi: ":PULS:WIDT", help: "both laser pulses" },
  DELAY: { group: "timing", label: "Δt (CH2 delay)", kind: "ns", scpi: ":PULS:DOUB:DEL", help: "CH2 rise after CH1 rise" },
  COMBINE: { group: "timing", label: "Outputs", kind: "select", scpi: ":OUTP:COMB",
    options: [[0, "Split"], [1, "Combined"]] },  // the realized line spells out the routing
  MARKERWIDTH: { group: "timing", label: "Marker width", kind: "ns", scpi: ":MARK:WIDT", help: "camera trigger marker" },
  TRIGSOURCE: { group: "timing", label: "Camera trigger and Sync Out", kind: "select", scpi: ":OUTP:TRIG:SOUR",
    options: [[0, "Marker"], [1, "Copy of CH1"]] },
  // A calibration of the board: the board stores it in flash and refuses it while ARMED.
  // "Calibrate Sync Out" (calibrateJ12()) lets the board measure and set it; the field stays
  // for a value set by hand.
  EXTSYNCOFFSET: { group: "timing", label: "Sync Out offset to the trigger", kind: "sns", unit: "ns", scpi: ":OUTP:EXTS:OFFS" },
  PIXGATE: { group: "pix", label: "Gate", kind: "select", scpi: ":PIX:GATE",
    options: [[0, "Off"], [1, "While ARMED"], [2, "Always"]] },
  PIXLEAD: { group: "pix", label: "Release before CH1", kind: "ns", scpi: ":PIX:LEAD" },
  PIXLAG: { group: "pix", label: "Reset after last pulse", kind: "ns", scpi: ":PIX:LAG" },
};
const GROUP_BOX = { timing: "timingFields", pix: "pixFields", other: "otherFields" };
let snap = null;        // last /api/state reply
let dirty = {};         // NAME -> text typed by the user, not yet applied
let fitMode = "pulses";
let logSeq = 0;
let polling = false;

// ---------------------------------------------------------------- units
function parseWithUnits(text, kind) {
  const s = String(text).trim().replace(/,/g, "").replace(/\s+/g, "");
  if (kind === "count" || kind === "select") {
    if (!/^\d+$/.test(s)) throw new Error("whole number");
    return parseInt(s, 10);
  }
  if (kind === "sns") {
    // A signed time of a few clock cycles, in ns. The page does not round it: the digits
    // go to the board as typed (as text, so that no digit changes), and the board rounds
    // the value once, to whole clock cycles.
    const sm = /^([-+]?)(\d{0,9})(?:\.(\d{0,9}))?(?:ns)?$/i.exec(s);
    if (!sm || !(sm[2] || sm[3])) throw new Error("e.g. -10, 13.3 ns");
    const whole = sm[2].replace(/^0+(?=\d)/, "") || "0";
    const frac = (sm[3] || "").replace(/0+$/, "");
    const zero = /^0*$/.test(whole + frac);
    return (sm[1] === "-" && !zero ? "-" : "") + whole + (frac ? "." + frac : "");
  }
  const m = /^(\d+(?:\.\d*)?|\.\d+)([a-zA-Zµ]*)$/.exec(s);
  if (!m) throw new Error(kind === "ns" ? "e.g. 10000, 10us, 2.5 ms" : "e.g. 1000, 20k, 1 MHz");
  const v = parseFloat(m[1]);
  const u = m[2].toLowerCase().replace("µ", "u");
  const scale = kind === "ns"
    ? { "": 1, ns: 1, us: 1e3, ms: 1e6, s: 1e9 }[u]
    : { "": 1, hz: 1, k: 1e3, khz: 1e3, m: 1e6, mhz: 1e6 }[u];
  if (scale === undefined) throw new Error(kind === "ns" ? "unit ns, us, ms or s" : "unit Hz, kHz or MHz");
  const r = Math.round(v * scale);
  if (r > 4294967295) throw new Error("too large");
  return r;
}

function fmtTime(sec, digits = 3) {
  const a = Math.abs(sec);
  if (a === 0) return "0 s";
  const [scale, unit] = a < 1e-6 ? [1e9, "ns"] : a < 1e-3 ? [1e6, "µs"] : a < 1 ? [1e3, "ms"] : [1, "s"];
  return (sec * scale).toFixed(digits).replace(/\.?0+$/, "") + " " + unit;
}
function fmtNsExact(cycles, clk) { return (cycles * 1e9 / clk).toFixed(3) + " ns"; }
// An entry of the board's error queue, <code>,"<text>" (text: "<message>;<detail>"), as
// one sentence. Any other text comes back unchanged.
function fmtErr(raw) {
  const m = /^([-+]?\d+),"(.*)"$/.exec(String(raw || ""));
  if (!m) return String(raw || "");
  const text = m[2].replace(/""/g, '"'), i = text.indexOf(";");
  return (i < 0 ? text : text.slice(0, i) + ": " + text.slice(i + 1)) + " (error " + m[1] + ")";
}

// The same rule as mask_secret() in piebv_device.py: from the first token that starts
// with PASS (the passphrase header, any case and form) to the end of the line.
function maskSecret(line) {
  const m = /(^|[:;\s*])(pass(?:word)?)/i.exec(line);
  return m ? line.slice(0, m.index + m[1].length) + m[2] + " ********" : line;
}

// *IDN? -> "PiEBV <model> · serial <serial> · firmware <firmware>".
function fmtIdentity(idn) {
  const p = String(idn || "").split(",");
  return p.length >= 4 ? p[0] + " " + p[1] + " · serial " + p[2] + " · firmware " + p.slice(3).join(",") : String(idn || "");
}

function fmtHz(hz) {
  if (hz >= 1e6) return (hz / 1e6).toFixed(6).replace(/\.?0+$/, "") + " MHz";
  if (hz >= 1e3) return (hz / 1e3).toFixed(6).replace(/\.?0+$/, "") + " kHz";
  return hz.toFixed(3).replace(/\.?0+$/, "") + " Hz";
}

// ---------------------------------------------------------------- API
async function api(path, body) {
  if (window.boardApi) return window.boardApi(path, body);  // the page that the board serves (board.js)
  const opt = body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
  const r = await fetch(path, opt);
  const j = await r.json().catch(() => ({ error: "bad reply from the GUI server" }));
  if (!r.ok && !j.state) throw new Error(j.error || r.statusText);
  return j;
}

function toast(msg) {
  const t = $("toast");
  t.textContent = msg;
  t.classList.add("show");
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => t.classList.remove("show"), 2200);
}

// ---------------------------------------------------------------- connection
async function loadPorts() {
  const sel = $("target");
  const keep = sel.value;
  let info = { ports: [], sim: false };
  try { info = await api("/api/ports"); } catch (e) { /* server not reachable */ }
  sel.replaceChildren();
  for (const p of info.ports) {
    const o = document.createElement("option");
    o.value = p.device;
    o.textContent = p.device + (p.piebv ? " — PiEBV" : p.description ? " — " + p.description : "");
    sel.appendChild(o);
  }
  if (info.sim) sel.appendChild(new Option("Simulator (no hardware)", "sim"));
  sel.appendChild(new Option("Other port or URL…", "__custom"));
  if ([...sel.options].some((o) => o.value === keep)) sel.value = keep;
  $("customTarget").hidden = sel.value !== "__custom";
}

async function toggleConnect() {
  const btn = $("connectBtn");
  btn.disabled = true;
  try {
    if (snap && snap.connected) {
      snap = await api("/api/disconnect", {});
      wifiForget();
    } else {
      let target = $("target").value;
      if (target === "__custom") target = $("customTarget").value.trim();
      if (!target) throw new Error("choose a port");
      snap = await api("/api/connect", { target });
      // After any log fetch still on its way (it holds the old link's sequence numbers).
      logFetch = logFetch.then(() => { logSeq = 0; $("console").replaceChildren(); });
      dirty = {};
      wifiSsidDirty = false;
      $("wifiPass").value = "";
      wifiMessage("");
    }
  } catch (e) {
    toast(String(e.message || e));
  }
  btn.disabled = false;
  render();
}

// ---------------------------------------------------------------- polling
// The console log is fetched from one place at a time: two fetches with the same
// `since` would show their entries twice.
let logFetch = Promise.resolve();
function fetchLog() {
  logFetch = logFetch.then(async () => {
    let lg = await api("/api/log?since=" + logSeq);
    // A counter below ours: the GUI server or the link was started again. Take its log
    // from the start.
    if (typeof lg.next === "number" && lg.next < logSeq) { logSeq = 0; lg = await api("/api/log?since=0"); }
    appendLog(lg.entries || []);
    logSeq = lg.next || logSeq;
  }).catch(() => {});  // a failed fetch must not stop the later ones
  return logFetch;
}

let unreachablePolls = 0;  // polls in a row that did not reach the GUI server
async function poll() {
  if (polling) return;
  polling = true;
  try {
    snap = await api("/api/state");
    unreachablePolls = 0;
    render();
    if (snap.connected) {
      await fetchLog();
    }
  } catch (e) {
    snap = { connected: false, error: "GUI server not reachable", unreachable: ++unreachablePolls };
    render();
  } finally {
    polling = false;
  }
}

// ---------------------------------------------------------------- arming
let armConfirmUntil = 0;
async function armClicked() {
  const btn = $("armBtn");
  if (Date.now() > armConfirmUntil) {
    armConfirmUntil = Date.now() + 3000;
    btn.textContent = "Click Again to ARM";
    btn.classList.add("confirm");
    setTimeout(() => { if (Date.now() > armConfirmUntil) { btn.textContent = "ARM"; btn.classList.remove("confirm"); } }, 3100);
    return;
  }
  armConfirmUntil = 0;
  btn.textContent = "ARM";
  btn.classList.remove("confirm");
  try {
    const r = await api("/api/arm", {});
    toast(r.reply || r.error);
    if (r.state) snap = r.state;
  } catch (e) { toast(String(e.message || e)); }
  render();
}

async function disarm(src) {
  if (!snap || !snap.connected) return;
  try {
    const r = await api("/api/disarm", {});
    toast((r.ok ? "Disarmed" : "DISARM not confirmed: " + (r.reply || r.error)) + (src ? " (" + src + ")" : ""));
    if (r.state) snap = r.state;
  } catch (e) { toast("DISARM failed: " + (e.message || e) + " — use the hardware E-stop"); }
  render();
}

// ---------------------------------------------------------------- settings
function fieldRow(name) {
  let row = document.querySelector('.field[data-name="' + name + '"]');
  if (row) return row;
  const meta = META[name] || { group: "other", label: name, kind: "count" };
  row = document.createElement("div");
  row.className = "field";
  row.dataset.name = name;
  const label = document.createElement("label");
  const id = "f_" + name;
  label.htmlFor = id;
  label.textContent = meta.label;
  const code = document.createElement("span");
  code.className = "code";
  code.textContent = meta.scpi || name;
  label.appendChild(code);
  const wrap = document.createElement("div");
  wrap.className = "input";
  let input;
  if (meta.kind === "select") {
    input = document.createElement("select");
    for (const [v, t] of meta.options) input.appendChild(new Option(t, String(v)));
  } else {
    input = document.createElement("input");
    input.type = "text";
    input.inputMode = "decimal";
    input.autocomplete = "off";
    input.spellcheck = false;
  }
  input.id = id;
  const unit = document.createElement("span");
  unit.className = "unit";
  unit.textContent = meta.unit || (meta.kind === "ns" ? "ns" : meta.kind === "hz" ? "Hz" : "");
  wrap.append(input);
  const realized = document.createElement("div");
  realized.className = "realized";
  const err = document.createElement("div");
  err.className = "error";
  if (meta.kind === "select") { row.classList.add("wide"); row.append(label, wrap, realized, err); }
  else row.append(label, wrap, unit, realized, err);
  if (name === "EXTSYNCOFFSET") {
    // The self-calibration: a button and its result, between the realized line and the error.
    const cal = document.createElement("div");
    cal.className = "cal";
    const btn = document.createElement("button");
    btn.type = "button";
    btn.id = "calJ12";
    btn.textContent = "Calibrate Sync Out";
    btn.addEventListener("click", calibrateJ12);
    const msg = document.createElement("span");
    msg.className = "cal-msg";
    msg.id = "calJ12Msg";
    msg.setAttribute("role", "status");
    cal.append(btn, msg);
    row.insertBefore(cal, err);
  }
  const markDirty = () => {
    dirty[name] = input.value;
    row.classList.add("dirty");
    err.textContent = "";
    if (meta.kind === "ns" || meta.kind === "hz" || meta.kind === "sns") {
      try {
        const v = parseWithUnits(input.value, meta.kind);
        realized.textContent = "→ " + v.toLocaleString("en-US") + (meta.kind === "hz" ? " Hz" : " ns") + " (press Enter or Apply)";
      } catch (e) { realized.textContent = e.message; }
    }
  };
  input.addEventListener("input", markDirty);
  input.addEventListener("change", markDirty);
  input.addEventListener("keydown", (ev) => {
    if (ev.key === "Enter") { ev.preventDefault(); applyNames([name]); }
  });
  $(GROUP_BOX[meta.group] || "otherFields").appendChild(row);
  return row;
}

function realizedText(name, f, clk) {
  if (f.mode) return f.mode;
  if (f.unit === "ns" && f.cycles !== undefined) {
    return "realized " + f.actual.toFixed(3) + " ns · " + f.cycles.toLocaleString("en-US") + " cycles" +
      (f.actual >= 1000 ? " (" + fmtTime(f.actual * 1e-9) + ")" : "");
  }
  if (f.unit === "Hz" && f.cycles !== undefined) {
    return "realized " + f.actual.toFixed(3) + " Hz · period " + fmtTime(f.cycles / clk, 6);
  }
  return f.text || "";
}

async function applyNames(names) {
  const settings = {};
  for (const n of names) {
    if (!(n in dirty)) continue;
    const row = fieldRow(n);
    const meta = META[n] || { kind: "count" };
    try {
      settings[n] = parseWithUnits(dirty[n], meta.kind);
    } catch (e) {
      row.querySelector(".error").textContent = n + ": " + e.message;
      return;
    }
  }
  if (!Object.keys(settings).length) { toast("Nothing changed"); return; }
  try {
    const r = await api("/api/apply", { settings });
    if (r.error) toast(r.error);
    for (const res of r.results || []) {
      const row = fieldRow(res.name);
      if (res.ok) {
        delete dirty[res.name];
        row.classList.remove("dirty");
        // Error 101 is a warning: the value is in use, but the board did not store it.
        row.querySelector(".error").textContent = /^0,/.test(res.reply) ? "" : fmtErr(res.reply);
      } else {
        row.querySelector(".error").textContent = fmtErr(res.reply);
      }
    }
    if (r.state) snap = r.state;
  } catch (e) { toast(String(e.message || e)); }
  render();
}

// The J12 self-calibration (:OUTP:EXTS:CAL?): the board measures the time from the camera
// trigger to J12 with its phase detector and sets the J12 offset. It needs the 15 V
// supply, takes about 0.2 s, and sends its own pulses to the camera trigger and to J12.
let calBusy = false;
const fmtSignedNs = (v) => (v > 0 ? "+" : "") + v.toFixed(3) + " ns";
async function calibrateJ12() {
  if (calBusy || !snap || !snap.connected) return;
  const row = fieldRow("EXTSYNCOFFSET");
  const msg = $("calJ12Msg");
  const err = row.querySelector(".error");
  calBusy = true;
  msg.textContent = "Measuring…";
  err.textContent = "";
  render();
  try {
    const r = await api("/api/calibrate", {});
    const res = r.result;
    if (r.state) snap = r.state;
    if (!res) {
      msg.textContent = "";
      err.textContent = r.error || "no result";
    } else if (res.ok) {
      delete dirty.EXTSYNCOFFSET;  // the field shows the offset that the board set
      row.classList.remove("dirty");
      msg.textContent = "Measured: Sync Out " + fmtSignedNs(res.d_ns) + " from the trigger · offset set " + fmtSignedNs(res.offset_ns) +
        " · remaining " + fmtSignedNs(res.remaining_ns) + (res.stored ? " · stored" : "");
      err.textContent = res.stored ? "" : "In use, but not stored: " + (res.text || "no reason given");
    } else {
      msg.textContent = res.d_ns === null ? "" : "Measured: Sync Out " + fmtSignedNs(res.d_ns) + " from the trigger · offset not changed";
      err.textContent = "Not calibrated: " + (res.text || "error " + res.code);
    }
  } catch (e) {
    msg.textContent = "";
    err.textContent = String(e.message || e);
  }
  calBusy = false;
  render();
}

function applyGroup(group) {
  applyNames(Object.keys(dirty).filter((n) => ((META[n] || {}).group || "other") === group));
}

// ---------------------------------------------------------------- network (Wi-Fi)
// The board's Wi-Fi set-up. The board takes it only on its USB port and only while
// DISARMED; the card shows why when it cannot be changed. The passphrase is sent once
// and never read back: the board reports only SET or NONE.
let wifiSsidDirty = false;
let wifiBusy = false;
let wifiBlocked = "";   // why the set-up cannot change now ("" = it can); set by renderWifi()

function wifiMessage(text, bad) {
  const m = $("wifiMsg");
  m.textContent = text || "";
  m.classList.toggle("bad", !!bad);
}

// True if a join with an empty passphrase field keeps the board's passphrase: only for
// the network that the board has in use.
function wifiKeepsPassphrase() {
  const sys = snap && snap.status ? snap.status.system : null;
  // WIFI_PENDING=1: the board holds a name or passphrase that was sent but not joined;
  // a join without a passphrase would take that.
  return !!(sys && sys.WIFI_SSID && $("wifiSsid").value === sys.WIFI_SSID && sys.WIFI_PENDING !== "1");
}

function wifiForget() {  // nothing typed stays in the page after the link is gone
  wifiSsidDirty = false;
  $("wifiPass").value = "";
  $("wifiOpen").checked = false;
}

async function wifiAction(action) {
  // The same rule as for the buttons, also for Enter in a field.
  if (wifiBusy || wifiBlocked || !(snap && snap.connected)) return;
  const body = { action };
  if (action === "on") {
    body.ssid = $("wifiSsid").value;
    if ($("wifiOpen").checked) body.passphrase = "";
    else if ($("wifiPass").value !== "") body.passphrase = $("wifiPass").value;
    else if (!body.ssid) {
      wifiMessage("Type the network name.", true);
      return;
    } else if (!wifiKeepsPassphrase()) {
      // A passphrase is never carried over to another network.
      const sys = snap && snap.status ? snap.status.system : {};
      wifiMessage((sys.WIFI_PENDING === "1" ? "The board holds a name or passphrase that was sent but not joined. " : "") +
        "Type the passphrase of this network, or tick Open network.", true);
      return;
    }  // else: no passphrase in the request = the board keeps the one of the network in use
  }
  if (action === "clear" && !window.confirm("Erase the network name and the passphrase from the board?")) return;
  wifiBusy = true;
  wifiMessage(action === "on" ? "Starting the radio and joining…" : "Working…", false);
  render();
  try {
    const r = await api("/api/wifi", body);
    const last = (r.replies || []).slice(-1)[0] || r.error || "";
    // warning: a success that is in use but not stored (error 101), lost at power-off.
    wifiMessage(last, !r.ok || !!r.warning);
    // After an action that the board accepted, the passphrase does not stay in the
    // page ("Switch off" keeps a typed name). A refused join keeps the fields as typed
    // for the next try: every join sends them again.
    if (r.ok) {
      if (action === "off") $("wifiPass").value = "";
      else wifiForget();
    }
    if (r.state) snap = r.state;
  } catch (e) { wifiMessage(String(e.message || e), true); }
  wifiBusy = false;
  render();
}

function renderWifi(sys, connected) {
  const card = $("wifiCard");
  const state = sys && sys.WIFI_STATE;
  // No Wi-Fi state: not connected. A single missed poll (status absent while still
  // connected) leaves the card as it is.
  if (!state && connected && snap && !snap.status) return;
  card.hidden = !state;
  if (!state) {
    wifiBlocked = "not connected";
    // The link is closed: nothing typed stays. A single poll that did not reach the
    // GUI server is not that (the link may still be open); three in a row are.
    if (!connected && !(snap && snap.unreachable && snap.unreachable < 3)) wifiForget();
    return;
  }
  const none = (v) => !v || v === "NONE";
  const ip = sys.WIFI_IP, port = sys.NET_PORT || "4242";
  $("wifiPort").textContent = port;
  const available = state !== "UNAVAILABLE";  // a firmware image without a radio
  $("wifiForm").hidden = !available;
  const rows = [["State", sys.WIFI]];
  if (available) {
    rows.push(
      ["Network", sys.WIFI_SSID ? sys.WIFI_SSID + (sys.WIFI_PASS === "SET" ? " (passphrase set)" : " (no passphrase)") : "not set"],
      ["Address", none(ip) ? "none" : ip + " · connect to socket://" + ip + ":" + port],
      ["Signal", none(sys.WIFI_RSSI_DBM) ? "—" : sys.WIFI_RSSI_DBM + " dBm"],
      ["Radio address (MAC)", sys.WIFI_MAC || "?"],
      ["Network host", none(sys.NET_CLIENT) ? "none" : sys.NET_CLIENT],
      ["At power-up", sys.WIFI_AT_POWER_UP === "1" ? "joins the network" : "radio off"],
      // WIFI_SAVED=1 (:SYST:COMM:WLAN:SAV? 1): the set-up in use is the one the board loads at power-up.
      ["Stored in the board", sys.WIFI_SAVED !== "1" ? "no: at the next power-up the board uses the set-up in its flash, not this one"
        : sys.WIFI_SSID ? "yes" : "nothing is set up"],
    );
  }
  kv($("wifiInfo"), rows);
  if (!available) { $("wifiHint").textContent = ""; return; }

  const ssid = $("wifiSsid");
  if (!wifiSsidDirty && document.activeElement !== ssid) ssid.value = sys.WIFI_SSID || "";
  $("wifiPass").disabled = $("wifiOpen").checked;
  $("wifiPass").placeholder = $("wifiOpen").checked ? ""
    : wifiKeepsPassphrase() && sys.WIFI_PASS === "SET" ? "unchanged" : "8 to 63 characters";
  // Why the set-up cannot change now, in the board's own terms.
  const overNetwork = connected && /^socket:/i.test(snap.target || "");
  const why = overNetwork ? "This page is connected over the network. The board changes its Wi-Fi set-up only over its USB port: connect to its serial port to change it."
    : sys.ARMED ? "DISARM first: the board refuses a Wi-Fi change while ARMED. The radio start and the flash write stop its command loop for a moment."
    : "";
  wifiBlocked = why;
  for (const b of document.querySelectorAll(".wifi-act")) b.disabled = !connected || wifiBusy || !!why;
  for (const i of [ssid, $("wifiOpen")]) i.disabled = overNetwork;
  if (overNetwork) $("wifiPass").disabled = true;
  $("wifiHint").textContent = why || "The link has no password and no encryption: every computer that can reach the board on the network can send ARM. A lost link does not disarm. The board joins open networks and WPA2 networks with a shared passphrase. The name and the passphrase are stored in the board as plain text.";
}

// ---------------------------------------------------------------- rendering
function render() {
  const connected = !!(snap && snap.connected);
  document.body.classList.toggle("disconnected", !connected);
  $("connectBtn").textContent = connected ? "Disconnect" : "Connect";
  $("target").disabled = connected;
  $("customTarget").disabled = connected;
  $("ident").textContent = connected ? (fmtIdentity(snap.identity) || snap.target) : (snap && snap.error ? snap.error : "Not connected");
  $("ident").title = $("ident").textContent;
  // No ARM while a Wi-Fi action runs: it would wait behind it for seconds.
  for (const b of document.querySelectorAll("#armBtn, .apply, #cmdSend")) b.disabled = !connected || (b.id === "armBtn" && wifiBusy);
  for (const b of document.querySelectorAll(".disarm")) b.disabled = !connected;

  const st = connected ? snap.status : null;
  const sys = st ? st.system : {};
  const pill = $("armPill");
  const pending = st ? parseInt(sys.START_PENDING_US || "0", 10) : 0;
  pill.className = "pill" + (st && sys.ARMED ? (pending > 0 ? " pending" : " armed") : "");
  $("armText").textContent = !st ? (connected ? "…" : "offline")
    : sys.ARMED ? (pending > 0 ? "ARMED · starting in " + fmtTime(pending * 1e-6, 0) : "ARMED") : "DISARMED";

  renderWifi(st ? sys : null, connected);
  if (!st) {
    if (connected && snap.error) $("ident").textContent = snap.error;
    renderSysline(null);
    renderCharts(null);
    return;
  }
  const clk = parseInt(sys.CLK || "150000000", 10);
  const names = Object.keys(META).filter((n) => n in st.fields).concat(st.order.filter((n) => !(n in META) && n !== "SYNC"));
  for (const name of names) {  // META order (laser settings, then the marker), then unknown keys
    const row = fieldRow(name);
    const f = st.fields[name];
    const input = row.querySelector("input, select");
    if (!(name in dirty) && document.activeElement !== input) {
      input.value = String(f.value);
      row.querySelector(".realized").textContent = realizedText(name, f, clk);
    } else if (!(name in dirty)) {
      row.querySelector(".realized").textContent = realizedText(name, f, clk);
    }
  }
  const calBtn = $("calJ12");
  if (calBtn) {
    calBtn.disabled = !connected || !!sys.ARMED || calBusy;
    calBtn.title = sys.ARMED ? "DISARM first: the board refuses the calibration while ARMED."
      : "The board measures the time from the camera trigger to Sync Out and sets this offset. It needs the 15 V supply. " +
        "The cameras receive a burst of trigger pulses for about 0.2 s.";
    if (!("EXTSYNCOFFSET" in dirty)) {
      const realized = fieldRow("EXTSYNCOFFSET").querySelector(".realized");
      realized.textContent += sys.EXTSYNC_STORED === "1" ? " · stored in flash" : " · not in flash";
    }
  }
  $("pixCard").hidden = !st.fields.PIXGATE;
  $("otherCard").hidden = !$("otherFields").children.length;
  if (st.pixreset) {
    $("pixSummary").textContent = st.pixreset.on
      ? "Pixels free " + fmtTime(st.pixreset.free_ns * 1e-9) + " around each pair, in reset " + fmtTime(st.pixreset.reset_ns * 1e-9) + " per period (from CH1 + " + fmtTime(st.pixreset.start_ns * 1e-9) + ")."
      : "Gate off: the pixels are never held in reset.";
  }
  kv($("armInfo"), [
    ["Firmware", sys.ARMED ? "ARMED" : "DISARMED"],
    ["Start hold-off", pending > 0 ? fmtTime(pending * 1e-6, 0) : "none"],
    ["Hardware", sys.HW || "?"],
    ["Camera sync", sys.SYNC_HZ ? fmtHz(parseFloat(sys.SYNC_HZ)) : "?"],
  ]);
  renderSysline(sys, clk);
  renderCharts(st, clk);
}

// The board's system keys, compact, under the identity in the header. A watchdog reset
// or dropped replies are flagged.
function renderSysline(sys, clk) {
  const box = $("sysline");
  box.replaceChildren();
  if (!sys) return;
  const wdtResets = parseInt(sys.WDT_RESETS || "0", 10), dropped = parseInt(sys.TX_DROPPED || "0", 10);
  const items = [];
  // CLKMODE: STANDARD | OVERCLOCK (...) | STANDARD (jumper fitted, overclock off: why)
  const clkMode = sys.CLKMODE || "", overclockOff = clkMode.match(/^STANDARD \((jumper fitted, overclock off.*)\)$/);
  items.push(
    [fmtHz(clk) + " clock" + (clkMode.startsWith("OVERCLOCK") ? " (overclock jumper)" : "") +
      " (" + (1e9 / clk).toFixed(3) + " ns steps)", false],
  );
  if (overclockOff) items.push([overclockOff[1], true]);
  // A restart that the GUI saw (piebv_device: the board's uptime went back).
  if (sys.RESTART_AT) {
    const at = new Date(sys.RESTART_AT * 1000).toLocaleTimeString();
    items.push(["board restarted (seen at " + at + ", reset cause " + (sys.RESTART_CAUSE || "?") + ")", true]);
  }
  items.push(["last reset " + (sys.RESET || "?"), sys.RESET === "WATCHDOG"]);
  if (wdtResets > 0) items.push([wdtResets + " watchdog reset" + (wdtResets > 1 ? "s" : "") + " since power-on", true]);
  items.push(["watchdog " + (parseInt(sys.WDT_MS || "0", 10) / 1000) + " s", false]);
  items.push([dropped > 0 ? dropped.toLocaleString("en-US") + " reply bytes dropped" : "no replies dropped", dropped > 0]);
  items.forEach(([text, warn], i) => {
    if (i) box.append(" · ");
    const s = document.createElement("span");
    s.textContent = (warn ? "⚠ " : "") + text;
    if (warn) s.className = "warn";
    box.append(s);
  });
  box.title = box.textContent;
}

function kv(dl, pairs) {
  dl.replaceChildren();
  for (const [k, v] of pairs) {
    const dt = document.createElement("dt"); dt.textContent = k;
    const dd = document.createElement("dd"); dd.textContent = v;
    dl.append(dt, dd);
  }
}

function appendLog(entries) {
  const box = $("console");
  const atBottom = box.scrollHeight - box.scrollTop - box.clientHeight < 30;
  for (const e of entries) {
    const div = document.createElement("div");
    // An entry of the error queue (<code>,"<text>", code not 0) or an echo error line.
    const isErr = /^(ERR |[-+]?[1-9]\d*,")/.test(e.text);
    div.className = e.dir === ">" ? "in" : e.dir === "!" || isErr ? "err" : "out";
    div.textContent = (e.dir === ">" ? "> " : e.dir === "!" ? "! " : "  ") + e.text;
    box.appendChild(div);
  }
  while (box.children.length > 1500) box.removeChild(box.firstChild);
  if (atBottom) box.scrollTop = box.scrollHeight;
}

async function sendCommand() {
  const inp = $("cmdInput");
  const line = inp.value.trim();
  if (!line) return;
  inp.value = "";
  try {
    const r = await api("/api/command", { line });
    if (r.error) toast(r.error);
    if (r.state) snap = r.state;
  } catch (e) {  // refused by the GUI server, or the server is unreachable
    // The line never reached the server's console log: show it here, without a
    // passphrase (the server masks its own log entries the same way).
    appendLog([{ dir: ">", text: maskSecret(line) }, { dir: "<", text: "ERR " + maskSecret(String(e.message || e)) }]);
  }
  render();
  await fetchLog();
}

// ---------------------------------------------------------------- timing model
function timingModel(st, clk) {
  const f = st.fields, sys = st.system;
  const c = (k) => (f[k] && f[k].cycles !== undefined ? f[k].cycles : 0);
  const m = {
    clk, P: c("FREQ"), W: c("WIDTH"), D: c("DELAY"), MW: c("MARKERWIDTH"),
    trigCh1: !!(f.TRIGSOURCE && f.TRIGSOURCE.value),  // the camera trigger is a copy of the CH1 pulse
    combine: f.COMBINE ? f.COMBINE.value : 0,
    gate: f.PIXGATE ? f.PIXGATE.value : null,
    L: c("PIXLEAD"), G: c("PIXLAG"),
    armed: !!sys.ARMED,
  };
  m.TW = m.trigCh1 ? m.W : m.MW;  // width of the camera trigger pulse
  m.s = (cyc) => cyc / clk;  // cycles -> seconds
  return m;
}

// The rows of the diagram for pairs k0..k1 (pair k starts at k x period).
function buildRows(m, k0, k1) {
  const P = m.s(m.P), W = m.s(m.W), D = m.s(m.D), MW = m.s(m.TW), L = m.s(m.L), G = m.s(m.G);
  const ch1 = [], ch2 = [], mk = [], free = [];
  for (let k = k0; k <= k1; k++) {
    const t = k * P;
    ch1.push([t, t + W]);
    ch2.push([t + D, t + D + W]);
    mk.push([t, t + MW]);
    free.push([t - L, t + D + W + G]);
  }
  const l1 = m.combine ? ch1.concat(ch2) : ch1;
  const l2 = m.combine ? ch2.concat(ch1) : ch2;
  const lasersNote = m.armed ? "" : "Laser outputs are held LOW while DISARMED (drawn faint): the timing shown is what ARM will produce.";
  const rows = [
    { name: "Laser 1", sub: "J7" + (m.combine ? " · both pulses" : " · CH1"), color: 1, highs: l1, inactive: !m.armed, note: lasersNote, state: ["LOW", "HIGH"] },
    { name: "Laser 2", sub: "J8" + (m.combine ? " · both pulses" : " · CH2"), color: 2, highs: l2, inactive: !m.armed, note: lasersNote, state: ["LOW", "HIGH"] },
    m.trigCh1
      ? { name: "Trigger", sub: "copy of CH1", color: 3, highs: mk, inactive: !m.armed, state: ["LOW", "HIGH"],
          note: m.armed ? "" : "The camera trigger (:OUTP:TRIG:SOUR CH1) runs only while ARMED (drawn faint)." }
      : { name: "Marker", sub: "camera trigger", color: 3, highs: mk, state: ["LOW", "HIGH"] },
  ];
  if (m.gate !== null) {
    const on = m.gate > 0;
    rows.push({
      name: "Pixel reset", sub: "TDRSTN · low = reset", color: 4, washLow: on,
      highs: on ? free : [[-1e9, 1e9]],
      inactive: on && m.gate === 1 && !m.armed,
      note: !on ? "Pixel-reset gate off: TDRSTN stays high (no reset)." : m.gate === 1 && !m.armed ? "The pixel-reset gate (:PIX:GATE ARM) runs only while ARMED (drawn faint)." : "",
      state: ["reset", "free"],
    });
  }
  return rows;
}

// ---------------------------------------------------------------- charts
function el(tag, attrs, parent) {
  const e = document.createElementNS(SVGNS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (parent) parent.appendChild(e);
  return e;
}
function txt(parent, x, y, s, cls, anchor) {
  const t = el("text", { x, y, class: cls, "text-anchor": anchor || "start" }, parent);
  t.textContent = s;
  return t;
}
function niceStep(raw) {
  const p = Math.pow(10, Math.floor(Math.log10(raw)));
  const n = raw / p;
  return (n < 1.5 ? 1 : n < 3 ? 2 : n < 7 ? 5 : 10) * p;
}
function axisUnit(span) {
  return span < 2e-6 ? [1e9, "ns"] : span < 2e-3 ? [1e6, "µs"] : span < 2 ? [1e3, "ms"] : [1, "s"];
}
function mergeClip(intervals, t0, t1) {
  const v = intervals.map(([a, b]) => [Math.max(a, t0), Math.min(b, t1)]).filter(([a, b]) => b > a).sort((p, q) => p[0] - q[0]);
  const out = [];
  for (const iv of v) {
    if (out.length && iv[0] <= out[out.length - 1][1]) out[out.length - 1][1] = Math.max(out[out.length - 1][1], iv[1]);
    else out.push(iv.slice());
  }
  return out;
}

function drawChart(box, m, rows, t0, t1, opts) {
  const W = Math.max(320, box.clientWidth || 800);
  const left = 150, right = 16, top = opts.top || 22, rowH = 46, amp = 22, axisH = 26;
  const H = top + rows.length * rowH + axisH;
  const plotW = W - left - right;
  const X = (t) => left + ((t - t0) / (t1 - t0)) * plotW;
  const svg = el("svg", { viewBox: "0 0 " + W + " " + H, width: W, height: H, role: "img", "aria-label": opts.aria });
  let widened = false;

  // time grid + axis
  const span = t1 - t0;
  const [us, un] = axisUnit(span);
  const step = niceStep(span / Math.max(2, plotW / 95));
  for (let t = Math.ceil(t0 / step) * step; t <= t1 + step * 1e-9; t += step) {
    const x = X(t);
    el("line", { x1: x, x2: x, y1: top - 6, y2: H - axisH, class: "grid-line" }, svg);
    const v = Math.abs(t) < step * 1e-6 ? 0 : t * us;
    txt(svg, x, H - axisH + 16, (+v.toPrecision(6)).toString() + (x > W - 80 ? " " + un : ""), "tick", "middle");
  }
  el("line", { x1: left, x2: W - right, y1: H - axisH, y2: H - axisH, class: "axis-line" }, svg);
  txt(svg, left - 8, H - axisH + 16, un, "tick", "end");

  (opts.decorate || (() => {}))(svg, X, top);

  rows.forEach((r, i) => {
    const yLo = top + i * rowH + rowH - 12, yHi = yLo - amp;
    const color = "var(--series-" + r.color + ")";
    // row label + line key (the key carries the colour; the text stays in ink)
    el("line", { x1: 8, x2: 22, y1: yLo - amp / 2, y2: yLo - amp / 2, stroke: color, "stroke-width": 2, "stroke-linecap": "round" }, svg);
    txt(svg, 28, yLo - amp / 2 - 2, r.name, "row-label");
    txt(svg, 28, yLo - amp / 2 + 12, r.sub, "row-sub");
    const g = el("g", { class: r.inactive ? "inactive" : "" }, svg);
    const highs = mergeClip(r.highs, t0, t1);
    // change points
    let level = highs.length && highs[0][0] <= t0 ? 1 : 0;
    let d = "M" + X(t0) + " " + (level ? yHi : yLo);
    let lastX = X(t0);
    const washes = [];
    for (const [a, b] of highs) {
      let xa = Math.max(X(a), lastX), xb = X(b);
      if (a > t0) { d += " H" + xa + " V" + yHi; }
      if (b < t1) {
        if (xb - xa < 2) { xb = xa + 2; widened = true; }
        d += " H" + xb + " V" + yLo;
      } else xb = X(t1);
      washes.push([xa, xb]);
      lastX = xb;
    }
    d += " H" + X(t1);
    if (r.washLow) {  // shade the asserted (reset = low) state
      let prev = X(t0);
      for (const [xa, xb] of washes) { if (xa > prev) el("rect", { x: prev, y: yHi, width: xa - prev, height: amp, fill: color, class: "wash" }, g); prev = xb; }
      if (X(t1) > prev) el("rect", { x: prev, y: yHi, width: X(t1) - prev, height: amp, fill: color, class: "wash" }, g);
    } else {
      for (const [xa, xb] of washes) el("rect", { x: xa, y: yHi, width: Math.max(xb - xa, 0), height: amp, fill: color, class: "wash" }, g);
    }
    el("path", { d, stroke: color, class: "wave" }, g);
    const hs = r.highs;
    r.level = (t) => (hs.some(([a, b]) => t >= a && t < b) ? 1 : 0);
    r.y = [yHi, yLo];
  });

  (opts.annotate || (() => {}))(svg, X, rows, top, rowH);

  // hover: crosshair + one tooltip for every row
  const hair = el("line", { y1: top - 6, y2: H - axisH, class: "crosshair", visibility: "hidden" }, svg);
  const hit = el("rect", { x: left, y: 0, width: plotW, height: H - axisH, class: "hit" }, svg);
  const tip = document.createElement("div");
  tip.className = "tooltip";
  tip.hidden = true;
  const move = (ev) => {
    const rect = svg.getBoundingClientRect();
    const x = (ev.clientX - rect.left) * (W / rect.width);
    const t = t0 + ((x - left) / plotW) * (t1 - t0);
    hair.setAttribute("x1", x); hair.setAttribute("x2", x); hair.setAttribute("visibility", "visible");
    tip.replaceChildren();
    const head = document.createElement("div");
    head.className = "t";
    head.textContent = opts.timeLabel(t);
    tip.appendChild(head);
    for (const r of rows) {
      const line = document.createElement("div"); line.className = "r";
      const key = document.createElement("span"); key.className = "key"; key.style.background = "var(--series-" + r.color + ")";
      const v = document.createElement("span"); v.className = "v"; v.textContent = r.state[r.level(t)] || "";
      const n = document.createElement("span"); n.className = "n"; n.textContent = r.name;
      line.append(key, v, n);
      tip.appendChild(line);
    }
    tip.hidden = false;
    const bx = box.getBoundingClientRect();
    const px = ev.clientX - bx.left, py = ev.clientY - bx.top;
    tip.style.left = Math.min(px + 14, bx.width - 190) + "px";
    tip.style.top = Math.max(0, py - 20) + "px";
  };
  hit.addEventListener("pointermove", move);
  hit.addEventListener("pointerleave", () => { tip.hidden = true; hair.setAttribute("visibility", "hidden"); });

  box.replaceChildren(svg, tip);
  return widened;
}

function dimension(svg, x0, x1, y, label, W) {
  if (x1 - x0 < 12) {  // too narrow for a bracket: a label beside the mark
    if (x1 + label.length * 6.2 + 8 < W - 10) txt(svg, x1 + 6, y + 4, label, "dim-text");
    else txt(svg, x0 - 6, y + 4, label, "dim-text", "end");
    return;
  }
  el("path", { d: "M" + x0 + " " + (y - 4) + " V" + (y + 4) + " M" + x0 + " " + y + " H" + x1 + " M" + x1 + " " + (y - 4) + " V" + (y + 4), class: "dim" }, svg);
  const tw = label.length * 6.2;
  if (x1 - x0 > tw + 8) txt(svg, (x0 + x1) / 2, y - 5, label, "dim-text", "middle");
  else if (x1 + tw + 6 < W - 10) txt(svg, x1 + 5, y + 4, label, "dim-text");
  else txt(svg, x0 - 5, y + 4, label, "dim-text", "end");
}

function renderCharts(st, clk) {
  if (!st || !st.fields.FREQ || !st.fields.FREQ.cycles) {
    $("pairChart").replaceChildren();
    $("seqChart").replaceChildren();
    $("chartNote").textContent = st ? "" : "Connect to a PiEBV (or the simulator) to see its timing.";
    $("edgeTable").tBodies[0].replaceChildren();
    return;
  }
  const m = timingModel(st, clk);
  const P = m.s(m.P), W = m.s(m.W), D = m.s(m.D), L = m.s(m.L), G = m.s(m.G);
  const lastFall = Math.max(W, D + W);
  const gateOn = m.gate !== null && m.gate > 0;
  $("fitWindow").disabled = !gateOn;
  const useWindow = gateOn && fitMode === "window";
  let t0 = useWindow ? -L : 0, t1 = useWindow ? lastFall + G : lastFall;
  const pad = (t1 - t0) * 0.12 || W;
  t0 -= pad; t1 += pad;
  $("timingSub").textContent = "Δt " + fmtTime(D, 3) + " · pulse " + fmtTime(W, 3) + " · " + fmtHz(clk / m.P) +
    " (period " + fmtTime(P, 3) + ")" + (m.combine ? " · combined outputs" : "") + ". Time 0 = CH1 rising edge; realized values.";

  const pairRows = buildRows(m, -1, 1);
  const w1 = drawChart($("pairChart"), m, pairRows, t0, t1, {
    top: 26,
    aria: "Timing of one pulse pair",
    timeLabel: (t) => "t = " + fmtTime(t, 3) + " after CH1",
    annotate: (svg, X, rows) => {
      const Wpx = svg.viewBox.baseVal.width;
      const r1 = rows[0], r2 = rows[1];
      dimension(svg, X(0), X(W), r1.y[0] - 8, "width " + fmtTime(W, 3), Wpx);
      dimension(svg, X(0), X(D), r2.y[0] - 8, "Δt " + fmtTime(D, 3), Wpx);
      const px = rows.find((r) => r.name === "Pixel reset");
      if (px && gateOn) {
        if (X(-L) > X(t0)) dimension(svg, X(-L), X(0), px.y[0] - 8, "lead " + fmtTime(L, 3), Wpx);
        if (X(lastFall + G) < X(t1)) dimension(svg, X(lastFall), X(lastFall + G), px.y[0] - 8, "lag " + fmtTime(G, 3), Wpx);
      }
    },
  });

  // sequence: three pairs
  const K = 3;
  const s0 = (gateOn ? -L : 0) - 0.06 * P, s1 = (K - 1) * P + Math.max(lastFall + (gateOn ? G : 0), P * 0.35) + 0.06 * P;
  $("seqTitle").textContent = "Sequence: " + K + " consecutive pairs (period " + fmtTime(P, 3) + ")";
  const seqRows = buildRows(m, -1, K);
  const w2 = drawChart($("seqChart"), m, seqRows, s0, s1, {
    top: 22,
    aria: "Timing of three consecutive pulse pairs",
    timeLabel: (t) => {
      const k = Math.floor((t + P * 0.5) / P);
      return "t = " + fmtTime(t, 3) + " · pair " + (k + 1) + (Math.abs(t - k * P) > 0 ? " " + (t - k * P >= 0 ? "+" : "−") + fmtTime(Math.abs(t - k * P), 3) : "");
    },
    decorate: (svg, X, top) => {
      for (let k = 0; k < K; k++) txt(svg, X(k * P) + 3, top - 10, "pair " + (k + 1), "note");
    },
  });
  const notes = [];
  for (const r of pairRows) if (r.note && !notes.includes(r.note)) notes.push(r.note);
  if (w1 || w2) notes.push("Pulses narrower than 2 px are drawn 2 px wide.");
  if (m.combine) notes.push(":OUTP:COMB 1: both lasers carry CH1's and CH2's pulse.");
  $("chartNote").textContent = notes.join(" ");
  renderEdges(m);
}

function renderEdges(m) {
  const rows = [
    [1, "Laser 1", "rise", 0], [1, "Laser 1", "fall", m.W],
    [2, "Laser 2", "rise", m.D], [2, "Laser 2", "fall", m.D + m.W],
  ];
  if (m.combine) rows.push([1, "Laser 1", "rise (CH2)", m.D], [1, "Laser 1", "fall (CH2)", m.D + m.W], [2, "Laser 2", "rise (CH1)", 0], [2, "Laser 2", "fall (CH1)", m.W]);
  rows.push([3, m.trigCh1 ? "Trigger" : "Marker", "rise", 0], [3, m.trigCh1 ? "Trigger" : "Marker", "fall", m.TW]);
  if (m.gate) rows.push([4, "Pixel reset", "released (TDRSTN high)", -m.L], [4, "Pixel reset", "asserted (TDRSTN low)", Math.max(m.W, m.D + m.W) + m.G]);
  rows.push([1, "Next pair", "CH1 rise", m.P]);
  rows.sort((a, b) => a[3] - b[3]);
  const tb = $("edgeTable").tBodies[0];
  tb.replaceChildren();
  for (const [c, name, edge, cyc] of rows) {
    const tr = document.createElement("tr");
    const td1 = document.createElement("td");
    const sw = document.createElement("span"); sw.className = "swatch"; sw.style.background = "var(--series-" + c + ")";
    td1.append(sw, document.createTextNode(name));
    const td2 = document.createElement("td"); td2.textContent = edge;
    const td3 = document.createElement("td"); td3.className = "num"; td3.textContent = fmtNsExact(cyc, m.clk);
    const td4 = document.createElement("td"); td4.className = "num"; td4.textContent = cyc.toLocaleString("en-US");
    tr.append(td1, td2, td3, td4);
    tb.appendChild(tr);
  }
}

// ---------------------------------------------------------------- wiring
function remember(key, value) { try { localStorage.setItem("piebv." + key, value); } catch (e) { /* storage off */ } }
function recall(key) { try { return localStorage.getItem("piebv." + key); } catch (e) { return null; } }

const THEMES = ["auto", "light", "dark"];
function setTheme(t) {
  if (t === "auto") document.documentElement.removeAttribute("data-theme");
  else document.documentElement.setAttribute("data-theme", t);
  $("themeBtn").title = "Colour theme: " + (t === "auto" ? "follows the system" : t);
  remember("theme", t);
}

function setFit(mode) {
  fitMode = mode;
  remember("fit", mode);
  $("fitPulses").setAttribute("aria-pressed", String(mode === "pulses"));
  $("fitWindow").setAttribute("aria-pressed", String(mode === "window"));
  render();
}

window.addEventListener("DOMContentLoaded", async () => {
  $("target").addEventListener("change", () => { $("customTarget").hidden = $("target").value !== "__custom"; });
  $("connectBtn").addEventListener("click", toggleConnect);
  $("refreshPorts").addEventListener("click", loadPorts);
  $("armBtn").addEventListener("click", armClicked);
  $("disarmBtn").addEventListener("click", () => disarm());
  $("disarmBtn2").addEventListener("click", () => disarm());
  $("fitPulses").addEventListener("click", () => setFit("pulses"));
  $("fitWindow").addEventListener("click", () => setFit("window"));
  for (const b of document.querySelectorAll(".apply")) b.addEventListener("click", () => applyGroup(b.dataset.group));
  $("wifiOn").addEventListener("click", () => wifiAction("on"));
  $("wifiOff").addEventListener("click", () => wifiAction("off"));
  $("wifiClear").addEventListener("click", () => wifiAction("clear"));
  $("wifiSsid").addEventListener("input", () => { wifiSsidDirty = true; render(); });
  $("wifiOpen").addEventListener("change", render);
  for (const id of ["wifiSsid", "wifiPass"]) {
    $(id).addEventListener("keydown", (ev) => { if (ev.key === "Enter") { ev.preventDefault(); wifiAction("on"); } });
  }
  $("cmdSend").addEventListener("click", sendCommand);
  $("cmdInput").addEventListener("keydown", (ev) => { if (ev.key === "Enter") { ev.preventDefault(); sendCommand(); } });
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") disarm("Esc");  // anywhere on the page, including inside a field
  });
  const q = new URLSearchParams(location.search);
  setTheme(q.get("theme") || recall("theme") || "auto");
  $("themeBtn").addEventListener("click", () => {
    const cur = document.documentElement.getAttribute("data-theme") || "auto";
    setTheme(THEMES[(THEMES.indexOf(cur) + 1) % THEMES.length]);
  });
  const fit = q.get("fit") || recall("fit");
  if (fit === "window" || fit === "pulses") setFit(fit);
  let resizeTimer = 0;
  new ResizeObserver(() => { clearTimeout(resizeTimer); resizeTimer = setTimeout(render, 80); }).observe($("timingCard"));
  await loadPorts();
  await poll();
  setInterval(poll, 1000);
});
