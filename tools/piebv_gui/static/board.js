"use strict";
// Only in the page that the board itself serves (tools/web_page.py puts it before app.js).
// It takes the place of piebv_gui.py and piebv_device.py: it gives app.js the same JSON
// replies, and gets them with SCPI messages to POST /scpi (src/web_link.h). Keep the
// settings, the status messages and the texts in step with piebv_device.py.
(() => {
  document.documentElement.classList.add("onboard");
  // app.js: "socket:" = no Wi-Fi changes from here. The address is that of src/usb_net.cpp.
  const target = location.hostname === "192.168.242.1" ? "usb" : "socket://" + location.host;

  // ---- link
  async function post(text, timeoutMs = 4000) {
    const r = await fetch("/scpi", {
      method: "POST", headers: { "X-PiEBV": "1", "Content-Type": "text/plain" }, body: text,
      signal: AbortSignal.timeout(timeoutMs),
    });
    const reply = await r.text();
    if (!r.ok) throw new Error(reply.trim());
    return reply.split("\r\n").slice(0, -1);
  }
  let tail = Promise.resolve();  // one exchange at a time (except DISARM)
  function queued(fn) {
    const p = tail.then(fn);
    tail = p.catch(() => {});
    return p;
  }

  // ---- console log
  const entries = [];
  let seq = 0;
  function log(dir, text) {
    entries.push({ seq: ++seq, dir, text });
    if (entries.length > 2000) entries.shift();
  }

  // ---- SCPI text
  const splitUnits = (line) => line.match(/(?:"[^"]*"|[^;"])+/g) || [];
  const unquote = (s) => (/^".*"$/.test(s) ? s.slice(1, -1).replace(/""/g, '"') : s);
  const num = (s) => { const v = parseFloat(s); return Math.abs(v) >= 9.9e37 ? null : v; };  // 9.91E+37: no value
  const code = (entry) => parseInt(entry, 10);

  // Runs one message and reads the errors it left. Each POST starts with an empty queue.
  const SYNC = "1;1";
  async function run(message, timeoutMs) {
    log(">", maskSecret(message));
    const lines = await post(message + "\n*OPC?;*OPC?" + "\n:SYST:ERR?".repeat(8) + "\n", timeoutMs);
    const at = lines.lastIndexOf(SYNC);
    if (at < 0) throw new Error("unexpected reply of the board");
    const secret = maskSecret(message) !== message;
    const show = (l) => (secret ? maskSecret(l) : l);
    const got = lines.slice(0, at).map(show), errs = lines.slice(at + 1).filter((l) => code(l) !== 0).map(show);
    for (const l of got.concat(errs)) log("<", l);
    return { got, errs };
  }

  // ---- status
  const SETTINGS = {
    FREQ: [":FREQ", "hz"], WIDTH: [":PULS:WIDT", "s"], DELAY: [":PULS:DOUB:DEL", "s"], MARKERWIDTH: [":MARK:WIDT", "s"],
    TRIGSOURCE: [":OUTP:TRIG:SOUR", ["MARK", "CH1"],
      ["camera trigger and Sync Out: the marker, also while disarmed", "camera trigger and Sync Out: a copy of the CH1 pulse, only while armed"]],
    EXTSYNCOFFSET: [":OUTP:EXTS:OFFS", "s"],
    COMBINE: [":OUTP:COMB", ["0", "1"], ["CH1 on LASER 1, CH2 on LASER 2", "CH1 + CH2 on LASER 1 and LASER 2"]],
    PIXGATE: [":PIX:GATE", ["OFF", "ARM", "ALW"],
      ["off: no pixel reset", "pixels reset between pulse pairs while armed", "pixels reset between pulse pairs, also while disarmed"]],
    PIXLEAD: [":PIX:LEAD", "s"], PIXLAG: [":PIX:LAG", "s"],
  };
  const STATUS = [
    ["*IDN?", ["IDN"]],
    [":FREQ?;:PULS:PER?;:PULS:WIDT?;:PULS:DOUB:DEL?;:MARK:WIDT?;:OUTP:COMB?;:PIX:GATE?;:PIX:LEAD?;:PIX:LAG?",
      ["FREQ", "PERIOD", "WIDTH", "DELAY", "MARKERWIDTH", "COMBINE", "PIXGATE", "PIXLEAD", "PIXLAG"]],
    [":OUTP:TRIG:SOUR?;:OUTP:EXTS:OFFS?;:OUTP:EXTS:STOR?", ["TRIGSOURCE", "EXTSYNCOFFSET", "EXTSYNCSTORED"]],
    [":PIX:WIND?;:SOUR:SYNC:FREQ?;:OUTP?;:OUTP:PEND?", ["PIXWIN", "SYNC", "ARMED", "PENDING"]],
    [":DIAG:CLOC?;:DIAG:RES:CAUS?;:DIAG:WATC:RES?;:DIAG:WATC:PER?;:DIAG:TXDR?;:DIAG:UPT?",
      ["CLK", "RESET", "WDT_RESETS", "WDT_PER", "TX_DROPPED", "UPTIME"]],
    [":DIAG:HARD?", ["HW"]],
    [":DIAG:CLOC:MODE?", ["CLKMODE"]],
    [":SYST:COMM:WLAN?;SSID?;SEC?;PEND?;SAV?;MAC?;IPAD?;RSSI?;PORT?;CLI?",
      ["WLAN", "SSID", "SEC", "PEND", "SAV", "MAC", "IPAD", "RSSI", "PORT", "CLI"]],
    [":SYST:COMM:WLAN:LINK?", ["LINK"]],
  ];
  let identity = null, lastUptime = null, restart = null;

  async function readStatus() {
    const asked = performance.now() / 1000;
    const lines = await post(STATUS.map(([m]) => m).join("\n") + "\n");
    const r = {};
    STATUS.forEach(([, names], i) => {
      // *IDN? is not split; the note of LINK? can hold any character.
      const v = names.length === 1 ? [lines[i]] : splitUnits(lines[i] || "");
      if (lines.length !== STATUS.length || v.length !== names.length) throw new Error("unexpected status reply of the board");
      names.forEach((n, k) => { r[n] = v[k]; });
    });
    identity = r.IDN;
    // At least the time from the last reply to this request has passed on the board. (Not to
    // this reply: a slow network would look like a restart.) 2 s: the clocks.
    const uptime = parseFloat(r.UPTIME);
    if (lastUptime && uptime + 2 < lastUptime[0] + asked - lastUptime[1]) {
      restart = { RESTART_AT: Date.now() / 1000, RESTART_CAUSE: r.RESET };
      log("!", "The board restarted (reset cause: " + r.RESET + "). It is DISARMED, with the default settings unless they were sent again.");
    }
    lastUptime = [uptime, performance.now() / 1000];

    const clk = parseInt(r.CLK, 10), fields = {};
    for (const [name, [, kind, texts]] of Object.entries(SETTINGS)) {
      const v = parseFloat(r[name]);
      if (kind === "s") {
        fields[name] = { value: +(v * 1e9).toFixed(3), actual: v * 1e9, cycles: Math.round(v * clk), unit: "ns" };
      } else if (kind === "hz") {
        fields[name] = { value: +v.toFixed(3), actual: v, cycles: Math.round(parseFloat(r.PERIOD) * clk), unit: "Hz" };
      } else {
        const i = Math.max(0, kind.indexOf(r[name]));
        fields[name] = { value: i, mode: texts[i] };
      }
    }
    const [resetNs, startNs, freeNs] = r.PIXWIN.split(",").map((x) => parseFloat(x) * 1e9);
    const comma = r.LINK.indexOf(","), state = r.LINK.slice(0, comma), note = unquote(r.LINK.slice(comma + 1)), rssi = num(r.RSSI);
    const system = {
      ARMED: r.ARMED === "1", START_PENDING_US: String(Math.round(parseFloat(r.PENDING) * 1e6)),
      CLK: String(clk), CLKMODE: unquote(r.CLKMODE), HW: unquote(r.HW),
      RESET: r.RESET, WDT_RESETS: r.WDT_RESETS, WDT_MS: String(Math.round(parseFloat(r.WDT_PER) * 1000)),
      TX_DROPPED: r.TX_DROPPED, SYNC_HZ: r.SYNC, EXTSYNC_STORED: r.EXTSYNCSTORED,
      WIFI: state + (note ? " (" + note + ")" : ""), WIFI_STATE: state,
      WIFI_SSID: unquote(r.SSID), WIFI_PASS: r.SEC === "WPA2" ? "SET" : "NONE", WIFI_AT_POWER_UP: r.WLAN,
      WIFI_PENDING: r.PEND, WIFI_SAVED: r.SAV, WIFI_MAC: unquote(r.MAC), WIFI_IP: unquote(r.IPAD) || "NONE",
      WIFI_RSSI_DBM: rssi === null ? "NONE" : String(rssi), NET_PORT: r.PORT, NET_CLIENT: unquote(r.CLI) || "NONE",
      ...restart,
    };
    const pixreset = fields.PIXGATE.value ? { on: true, reset_ns: resetNs, start_ns: startNs, free_ns: freeNs } : { on: false };
    return { fields, order: Object.keys(SETTINGS), system, pixreset };
  }

  async function state() {
    try {
      const status = await queued(readStatus);
      return { connected: true, target, identity, status, error: null };
    } catch (e) {
      // Still "connected": the DISARM button must stay in use when one poll is lost.
      return { connected: true, target, identity, error: "no reply from the board: " + (e.message || e) };
    }
  }

  // ---- commands
  let disarms = 0;  // an ARM that waited is not sent if a DISARM came after it

  async function disarm() {
    ++disarms;
    log(">", "DISARM");
    // At once, beside any exchange that is under way. Then again behind it: a slow ARM
    // request could reach the board after the first DISARM.
    const first = post("DISARM\n").catch(() => {});
    const [reply] = await queued(() => post("DISARM\n:OUTP?\n"));
    await first;
    log("<", ":OUTP? " + reply);
    return { ok: reply === "0", reply: ":OUTP? " + reply };
  }

  function arm() {
    const asked = disarms;
    return queued(async () => {
      if (disarms !== asked) return { ok: false, reply: "ARM not sent: a DISARM came after it" };
      const { got, errs } = await run(":OUTP ON\n:OUTP?;:OUTP:PEND?");
      if (errs.length) return { ok: false, reply: "ARM refused: " + fmtErr(errs[0]) };
      const [on, pending] = splitUnits(got[0]);
      if (on !== "1") return { ok: false, reply: "ARM not confirmed: :OUTP? gave " + on };
      const us = Math.round(parseFloat(pending) * 1e6);
      return { ok: true, reply: "ARMED" + (us ? " (laser pulses start after a " + us + " us hold-off)" : "") };
    });
  }

  async function set(name, value) {
    const [head, kind] = SETTINGS[name];
    const { errs } = await run(head + " " + (kind === "s" ? value + "NS" : kind === "hz" ? value + "HZ" : kind[value]));
    const reply = errs[0] || '0,"No error"';
    return { name, ok: code(reply) === 0 || code(reply) === 101, reply };  // 101: in use, but not stored
  }

  // Rejected settings are tried again after the others: each is checked against the set in use.
  async function apply(settings) {
    const results = [];
    let pending = Object.keys(settings);
    while (pending.length) {
      const rejected = [];
      for (const n of pending) {
        const r = await set(n, settings[n]);
        (r.ok ? results : rejected).push(r);
      }
      if (rejected.length === pending.length) return results.concat(rejected);
      pending = rejected.map((r) => r.name);
    }
    return results;
  }

  async function calibrate() {
    const { got, errs } = await run(":OUTP:EXTS:CAL?", 6000);
    const none = { ok: false, code: errs.length ? code(errs[0]) : null, d_ns: null, offset_ns: null, remaining_ns: null, stored: false };
    if (got.length !== 1) return { ...none, text: errs.map(fmtErr).join("; ") || "no reply to :OUTP:EXTS:CAL?" };
    const p = got[0].split(","), c = code(p[0]);
    const [d, offset, remaining] = p.slice(1).map((x) => { const v = num(x); return v === null ? null : +(v * 1e9).toFixed(3); });
    const warning = errs.find((e) => code(e) === 101);
    return {
      ok: c === 0, code: c, d_ns: d, offset_ns: offset, remaining_ns: remaining, stored: c === 0 && !warning,
      text: errs.map(fmtErr).join("; "),
    };
  }

  // As wifi_setup() in piebv_device.py. The board checks the lengths and the characters.
  async function wifi({ action, ssid, passphrase }) {
    const quote = (s) => '"' + s.replace(/"/g, '""') + '"';
    for (const [what, text] of [["network name", ssid], ["passphrase", passphrase]]) {
      if (text && (/[\x00-\x1f\x7f]/.test(text) || text !== text.trim() || /disarm/i.test(text))) {
        throw new Error("the " + what + " cannot have control characters, a space at its start or end, or the letters 'disarm'");
      }
    }
    const steps = [];
    let sec = passphrase ? "WPA2" : "NONE";
    if (action === "on" && passphrase === undefined) {  // the board keeps the passphrase in use
      const [name, pending, now] = splitUnits((await run(":SYST:COMM:WLAN:SSID?;PEND?;SEC?")).got[0]);
      if (ssid !== unquote(name) || pending !== "0") throw new Error("type the passphrase of this network, or choose an open network");
      sec = now;
    } else if (action === "on") {
      steps.push(":SSID " + quote(ssid), ":PASS " + quote(passphrase));
    }
    steps.push({ on: " ON", off: " OFF", clear: ":CLE" }[action]);
    let warning = "";
    for (const s of steps) {
      const { errs } = await run(":SYST:COMM:WLAN" + s, 12000);  // the radio's power-up takes seconds
      if (errs.length && code(errs[0]) !== 101) return { ok: false, replies: [fmtErr(errs[0])] };
      if (errs.length) warning = fmtErr(errs[0]);  // in use, but not stored
    }
    if (action === "on") {
      const [name, now] = splitUnits((await run(":SYST:COMM:WLAN:SSID?;SEC?")).got[0]);
      if (unquote(name) !== ssid || now !== sec) return { ok: false, replies: ["the board uses another set-up than the one asked for"] };
    }
    const done = { on: "The board joins " + ssid + ".", off: "Radio off.", clear: "Set-up erased." }[action];
    return { ok: true, warning: !!warning, replies: [done + " " + (warning || "Stored.")] };
  }

  function command(line) {
    if (new TextEncoder().encode(line).length > 255 || /[\x00-\x1f\x7f]/.test(line)) {
      throw new Error("one program message without control characters, up to 255 bytes");
    }
    const asked = disarms;
    return queued(async () => {
      if (/OUTP/i.test(line) && disarms !== asked) {
        log("<", "not sent: a DISARM came after it");
        return;
      }
      await run(line, 6000);
    });
  }

  // ---- the routes of piebv_gui.py
  window.boardApi = async (path, body) => {
    const url = new URL(path, location.href);
    switch (url.pathname) {
      case "/api/state": return state();
      case "/api/ports": return { ports: [], sim: false };
      case "/api/log": return { entries: entries.filter((e) => e.seq > +url.searchParams.get("since")), next: seq };
      case "/api/disarm": { const r = await disarm(); return { ...r, state: await state() }; }
      case "/api/arm": { const r = await arm(); return { ...r, state: await state() }; }
      case "/api/apply": { const results = await queued(() => apply(body.settings)); return { results, state: await state() }; }
      case "/api/calibrate": { const result = await queued(calibrate); return { result, state: await state() }; }
      case "/api/wifi": { const r = await queued(() => wifi(body)); return { ...r, state: await state() }; }
      case "/api/command": await command(body.line); return { state: await state() };
      default: throw new Error("not available on the page of the board");
    }
  };
})();
