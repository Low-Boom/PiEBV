# PiEBV Python GUI (optional)

A program that serves the PiEBV control page from your computer. It drives the board over USB serial
or over its network link.

**You usually do not need this program.** The board serves the same page itself: connect the Pico's USB
cable and open `http://192.168.242.1/`
([Control page of the board](../../docs/CONNECTING.md#control-page-of-the-board)). Use this program:

- to try the page without a board, with the [simulator](#simulator);
- for a board with the `pico2` firmware image (plain Pico 2), which serves no page;
- to use the page through the serial port or TCP port 4242;
- to control the board from your own program, through the [JSON API](#json-api) or
  `piebv_device.py`.

[The page](#the-page) and [Console](#console) below also describe the page that the board serves.

## Running

Needs Python 3.8 or newer. For a real board you also need pyserial:

```
python -m pip install pyserial
```

Then, from the repository root:

```
python tools/piebv_gui/piebv_gui.py --connect auto      # finds the PiEBV on USB, opens http://127.0.0.1:8765
python tools/piebv_gui/piebv_gui.py                     # choose the port on the page instead
python tools/piebv_gui/piebv_gui.py --connect COM7      # or /dev/ttyACM0, /dev/cu.usbmodem1101
python tools/piebv_gui/piebv_gui.py --connect sim       # no hardware: the simulator (see below)
```

| Option | Meaning |
|---|---|
| `--connect TARGET` | Connect at start-up. `TARGET` is a serial port, `auto` (the first device with the Pico's USB ID), `sim`, or a [pyserial URL](#network-wi-fi). Without it, pick the device on the page. |
| `--http-port N` | Web server port (default 8765) |
| `--host ADDR` | Interface to serve on. Default `127.0.0.1`: this computer only. See [Safety](#safety). |
| `--no-browser` | Do not open a browser window |

- **Only one program can have the serial port open at a time.** Close PuTTY, `pio device monitor`
  and similar tools before you connect.
- More than one browser tab can use the same server.

## Safety

- **Closing the page, disconnecting or stopping the server does not disarm.** Only DISARM does,
  from the page or from any other host. Your hardware interlock on J11 is the safety layer.
- **ARM needs two clicks within 3 s.** The button reads *Click Again to ARM* between them.
- **DISARM is one click, or Esc anywhere on the page**, even while you type in a field. It does not
  wait for another command. The page then reads `:OUTP?` to make sure that the outputs are disarmed.
- **An ARM that waited does not go out after a DISARM.** The console then shows *ARM not sent: a
  DISARM came after it*. The same rule applies to a console line that has `OUTP` in it.
- **`ARMED` does not mean that the outputs are live.** The indicator shows the firmware's arming
  state. The firmware cannot see the J11 interlock or the 12 V laser-rail power gate.
- **A command typed in the console is sent as it is.** That includes `:OUTP ON`, with no second
  click.
- **Serve to this computer only unless you trust the network.** The server has no login, so
  anyone who can reach the page can ARM the lasers. It listens on `127.0.0.1` by default.
  `--host 0.0.0.0` exposes it to the network and prints a warning.

## The page

Everything shown comes from the board: the page shows the values that the hardware makes after the
rounding, not the values that you typed.

| Part | What it does |
|---|---|
| Header | The name of the board, the system line, the theme button, the **ARMED** indicator and **DISARM**. With this program also the device list, **↻** (rescan) and **Connect**/**Disconnect**. |
| Arming | **ARM** and **DISARM**, the arming state, the start hold-off, the hardware status and the camera sync clock |
| Timing chart | One pulse pair: Laser 1, Laser 2, the camera trigger and the pixel reset. Time 0 is the start of the CH1 pulse. |
| Sequence chart | Three pulse pairs in a row |
| Edge table | The time of each edge after CH1, in ns and in clock cycles |
| Timing settings | The laser pulses, the camera trigger and Sync Out: see [below](#timing-settings) |
| Pixel-reset gate | The gate, its lead and lag times, and the reset window ([Pixel-reset gate](../../docs/COMMANDS.md#pixel-reset-gate)) |
| Network (Wi-Fi) | The state of the Wi-Fi link and its set-up: see [Network (Wi-Fi)](#network-wi-fi) |
| Console | All commands, replies and errors, and a line for your own commands: see [Console](#console) |

- **System line** (under the name): the clock, why the board last restarted, watchdog restarts, the
  watchdog period and dropped reply bytes. ⚠ marks a problem. The items are those of the
  [`:DIAG` queries](../../docs/COMMANDS.md#diagnostics).
- **Charts:** move the pointer over a chart to see the level of each signal at that time. **Pulses**
  shows the two laser pulses. **Pulses + Reset Window** also shows the lead and lag times of the
  pixel-reset gate. While DISARMED, the laser and camera trigger traces are faint: these outputs (and
  Sync Out) are LOW, and the chart shows the timing that ARM will give. The sync clock runs all the
  time and is not drawn.

### Enter values

- Type into a field and press **Enter** (that field only) or **Apply** (the whole card).
- Units are optional:

  | Kind | Plain number | With units |
  |---|---|---|
  | Times | ns | `10us`, `2.5 ms`, `100ns` |
  | Frequencies | Hz | `20k`, `1 MHz` |

- The page rounds a value to whole ns or Hz, and the board rounds it to whole clock cycles. The line
  below the field shows the result: `27ns` becomes 26.667 ns (4 cycles of 6.667 ns).
- A field that you changed but did not apply is outlined.
- **If the board does not accept a value,** the error is shown under the field, for example *Settings
  conflict: DELAY + WIDTH must fit in the period … (error -221)*. The old value stays in use.
- **Changes that depend on each other** (for example a longer Δt and a lower pair rate): type all of
  them, then click **Apply**. The page finds an order that the board accepts.

### Timing settings

| Field | Command | Meaning |
|---|---|---|
| Pair rate | `:FREQ` | Pulse pairs per second |
| Pulse width | `:PULS:WIDT` | Length of both laser pulses |
| Δt (CH2 delay) | `:PULS:DOUB:DEL` | From the start of the CH1 pulse to the start of the CH2 pulse |
| Outputs | `:OUTP:COMB` | *Split* or *Combined* ([Combined mode](../../docs/COMMANDS.md#combined-mode)) |
| Marker width | `:MARK:WIDT` | Length of the camera trigger pulse |
| Camera trigger and Sync Out | `:OUTP:TRIG:SOUR` | *Marker* or *Copy of CH1* ([Trigger source](../../docs/COMMANDS.md#trigger-source)) |
| Sync Out offset to the trigger | `:OUTP:EXTS:OFFS` | Moves the J12 pulse, −53.333 to +53.333 ns at 150 MHz ([offset](../../docs/COMMANDS.md#external-sync-out-offset)) |

The Sync Out offset is a calibration of the board:

- Type it in ns, with a sign and with decimals if you have them (`-11.4`). The page does not round it.
- The board stores it in flash and refuses a change while ARMED. The line below the field shows
  `stored in flash` or `not in flash`.
- A warning with error 101 means that the offset is in use, but only until power-off (for example at
  the 300 MHz clock).
- **Calibrate Sync Out** lets the board measure the offset and set it. Connect the 15 V charger and
  DISARM first. **The cameras get trigger pulses for approximately 0.2 s.** The page then shows the
  measured value, the offset and the remaining offset, or the error. Read
  [External Sync Out calibration](../../docs/COMMANDS.md#external-sync-out-calibration) first.

### Board restarts

A board that restarts (power loss, watchdog, reset button, firmware upload) is DISARMED and has the
default settings again. The page shows a restart that it sees: a line that starts with `!` in the
console, and **⚠ board restarted (seen at <time>, reset cause <cause>)** in the system line.

It does not see each restart. It misses one that occurred before the program (or the page of the board)
was started, one after a firmware upload with a different version, and one that comes less than 2 s
after another start.

## Console

- Type one line of [commands](../../docs/COMMANDS.md) and press **Enter**. Examples:

  | Line | Reply in the console |
  |---|---|
  | `*IDN?` | `PiEBV,<model>,<serial>,<firmware>` |
  | `:PULS:WIDT 200NS` | Nothing: a setting gives no reply. |
  | `:PULS:WIDT?;DOUB:DEL?;:FREQ?` | `2.000000000E-07;1.000000000E-05;1.000000000E+03` (one line) |
  | `FOO` | `-113,"Undefined header;FOO"` (an entry of the error queue, in red) |

- Times are in seconds and frequencies in hertz. Use a suffix for other units: `100NS`, `10US`,
  `2KHZ`.
- The console shows the errors of your line under it. You do not have to send `:SYST:ERR?`.
- The console does not show the status poll of the page (one each second).
- The [echo](../../docs/COMMANDS.md#echo-for-terminals) (`:SYST:ECHO`) stays off on the link of the
  page.
- A line can have up to 255 bytes and no control characters.
- A passphrase is shown as `********`, from the word `PASS` or `PASSWORD` to the end of the line.

## Network (Wi-Fi)

**Set up the Wi-Fi of the board.** Connect the page over the Pico's USB cable, with the lasers
DISARMED. In the *Network (Wi-Fi)* card:

1. Type the network name and the passphrase. For a network without a passphrase, tick *Open
   network*.
2. Click **Join and Store**.
3. Wait until *State* shows `CONNECTED`. *Address* then shows the address of the board.

- An empty passphrase field with the text *unchanged* keeps the passphrase of the network in use. For
  any other name, type the passphrase or tick *Open network*.
- **Switch Off** switches the radio off, now and at power-up. **Erase Set-Up** also erases the name
  and the passphrase.
- The result is shown under the buttons. A result that has *In use, but not stored* or error 101
  means that the set-up is lost at power-off (see [the limits](../../docs/CONNECTING.md#limits)).
- If the board refuses the join, the fields keep what you typed. Click **Join and Store** again.
- The buttons do nothing while ARMED, and while the page is connected over the network: the board
  changes its Wi-Fi set-up only over USB and only while DISARMED.
- While the board starts its radio (some seconds), the page shows no new state. **DISARM** is
  still sent at once, but the board reads it only after the radio start.
- In the page, the name and the passphrase cannot start or end with a space. They cannot contain the
  letters `disarm` in sequence.
- With the `pico2` firmware image the card shows the state `UNAVAILABLE` only.

**Connect this program over the network.** Give the address of the board and port 4242:

```
python tools/piebv_gui/piebv_gui.py --connect socket://192.168.1.37:4242
```

or type the URL into *Other port or URL…* in the device list. `piebv.local` works in place of the
address where the network supports mDNS. The program takes any
[pyserial URL](https://pyserial.readthedocs.io/en/latest/url_handlers.html).

- The board takes one host at a time on this port. Close other connections first.
- **The link has no password and no encryption, and a lost link does not disarm.** Read
  [the limits](../../docs/CONNECTING.md#limits).

## Simulator

`--connect sim` (or *Simulator (no hardware)* in the device list) runs
[`tools/piebv_sim`](../piebv_sim): the firmware's real command code on this computer. Build it once
(see its README). It is in the device list only when it is built.

- Set the environment variable `PIEBV_SIM_ARGS` to give the simulator its options, for example
  `PIEBV_SIM_ARGS="--j12-delay -8.2"` or `PIEBV_SIM_ARGS="--no-12v"`, to try **Calibrate Sync Out**
  with another delay or with its error.
- `--connect sim:PATH` starts another program that speaks the protocol on its standard input and
  output, for example a test wrapper around the simulator.

## Files

| File | Contents |
|---|---|
| `piebv_gui.py` | Web server: static files plus the JSON API below. Start here. |
| `piebv_device.py` | Device link: serial/URL and simulator transports, a thread-safe SCPI client (`PiEBV`) and the status read-out. Usable on its own from Python: `PiEBV("COM7")`. |
| `static/index.html`, `static/style.css`, `static/app.js` | The page. No build step and no external libraries; it works offline. |
| `static/board.js` | Only for the page that the board serves: the part of `piebv_device.py` that the page needs, in the browser. A change of the settings or the status messages in `piebv_device.py` must be made here too. |

The firmware build packs `static/` into the `pico2w` image (`tools/web_page.py`). The design of the
server is in the [design notes](../../docs/design/GUI.md).

## JSON API

Same origin, used by the page. A POST request takes a JSON object as its body.

| Route | Does |
|---|---|
| `GET /api/state` | Connection state, the identity (`*IDN?`) and the status: the settings with their realized values, and the system and Wi-Fi state |
| `GET /api/ports` | Serial ports (PiEBV boards flagged) and whether the simulator is built |
| `GET /api/log?since=N` | Console entries after sequence number `N`. `dir` is `>` (sent), `<` (received, or an error-queue entry) or `!` (a board restart). |
| `POST /api/connect` `{"target": "COM7"}` | Connect (`sim`, a port or a URL) |
| `POST /api/disconnect` | Close the link (does not disarm) |
| `POST /api/apply` `{"settings": {"FREQ": 15, "DELAY": 10000}}` | Set [the settings](#settings-of-apiapply). Returns the error-queue entry for each one: `0,"No error"` = accepted; `101` = in use, but not stored in flash. |
| `POST /api/calibrate` `{}` | The J12 self-calibration (`:OUTP:EXTS:CAL?`). Returns [`result`](#result-of-apicalibrate). |
| `POST /api/arm`, `POST /api/disarm` | Arm / disarm |
| `POST /api/command` `{"line": "*IDN?"}` | Any one program message; returns every reply line and then the error-queue entries |
| `POST /api/wifi` `{"action": "on", "ssid": "Lab Network", "passphrase": "…"}` | Wi-Fi set-up. `action` is `on`, `off` or `clear`. For `on`, leave out `passphrase` to keep the board's one, or send `""` for an open network. Returns `ok`, `warning` (in use, but not stored) and the result text. |

### Settings of `/api/apply`

| Name | Value |
|---|---|
| `FREQ` | Hz, a whole number |
| `WIDTH`, `DELAY`, `MARKERWIDTH`, `PIXLEAD`, `PIXLAG` | ns, a whole number |
| `EXTSYNCOFFSET` | ns, with a sign, as a number or as decimal text (`-56.6` or `"-56.6"`); at most 6 decimals are sent |
| `COMBINE` | 0 or 1 |
| `PIXGATE` | 0, 1 or 2 (`OFF`, `ARM`, `ALW`) |
| `TRIGSOURCE` | 0 or 1 (`MARK`, `CH1`) |

### Result of `/api/calibrate`

| Key | Meaning |
|---|---|
| `ok` | The offset is set |
| `code` | 0, or the board's error number |
| `d_ns` | Measured: J12 minus the camera trigger at offset 0. `null` if the board did not measure a value. |
| `offset_ns` | The offset in use |
| `remaining_ns` | `d_ns` + `offset_ns`. `null` if the board did not measure a value. |
| `stored` | The offset is in flash |
| `text` | The board's error or warning |
