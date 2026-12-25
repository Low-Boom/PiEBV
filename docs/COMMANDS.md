# Command reference

This page lists all commands of the PiEBV firmware. The commands are the same on all links: the
Pico's USB serial port, the control page and the network. How to connect is in
[Connecting](CONNECTING.md). The overview and the list of all pages are in the
[README](../README.md).

- **You know SCPI:** go to the [command tables](#commands).
- **You do not know SCPI:** read [Start here](#start-here) and the [examples](#examples).

**Contents:** [Start here](#start-here) · [Examples](#examples) ·
[Commands](#commands) ([pulse timing](#pulse-timing), [laser outputs](#laser-outputs),
[camera trigger](#camera-trigger-commands), [pixel-reset gate](#pixel-reset-gate-commands),
[common](#common-commands-ieee-4882), [system](#system), [diagnostics](#diagnostics),
[Wi-Fi](#network-link-wi-fi)) ·
[Arming and DISARM](#arming-and-disarm) · [Timing](#timing) · [Combined mode](#combined-mode) ·
[Camera trigger and External Sync Out](#camera-trigger-and-external-sync-out) ·
[Pixel-reset gate](#pixel-reset-gate) · [Wi-Fi set-up](#wi-fi-set-up) ·
[Echo for terminals](#echo-for-terminals) · [Syntax rules](#syntax-rules) ·
[Status registers](#status-registers) · [Errors](#errors)

## Start here

Type a command in the console of the [control page](CONNECTING.md#control-page-of-the-board) or in a
[serial terminal](CONNECTING.md#usb-serial), and press Enter.

1. Send `*IDN?`. The board replies with its name and its firmware version.
2. In a serial terminal, send `:SYST:ECHO ON`. Then the board also replies to each setting and to
   each error ([echo](#echo-for-terminals)). The control page shows the errors without it.
3. Send the settings, then arm with `:OUTP ON`. Read the [safety rules](SAFETY.md) before you arm.
4. Send `DISARM` to stop. It acts at once.

| To do this | Send |
|---|---|
| Set 15 pulse pairs per second | `:FREQ 15` |
| Set the length of both laser pulses | `:PULS:WIDT 100 NS` |
| Set the time from the Laser 1 pulse to the Laser 2 pulse | `:PULS:DOUB:DEL 10 US` |
| Read a value | The command with `?`: `:PULS:WIDT?` |
| Read the oldest error | `:SYST:ERR?` |
| Arm the laser outputs | `:OUTP ON` |
| Disarm | `DISARM` |

- **A time without a unit is in seconds.** Always write the unit: `100 NS`, `10 US`, `5 MS`.
- **A setting gives no reply.** If the board does not accept it, the error goes into the error
  queue, and the previous settings stay in use.
- **A query gives the value that the hardware makes.** The board rounds to clock steps of
  6.667 ns, so this is not always the value that you sent.
- The part of a word in capital letters is its short form: `:PULSe:WIDTh` is `:PULS:WIDT`. Upper
  case and lower case are the same.
- Put `;` between two commands on one line, and start each command with `:`.

The full rules are in [Syntax rules](#syntax-rules).

## Examples

In these examples, `->` shows the reply. A line without `->` gives no reply.

```
*IDN?                          ->  PiEBV,Pico 2 W,<board ID>,5dfedd5
:PULS:DOUB:DEL 1003 NS
:PULS:DOUB:DEL?                ->  1.000000000E-06
:PULS:WIDT 101NS;WIDT?         ->  1.000000000E-07
:FREQ 15;:FREQ?;:PULS:PER?     ->  1.500000000E+01;6.666666667E-02
:FREQ 7000;:FREQ?              ->  6.999860003E+03
:OUTP ON
:OUTP?;PEND?                   ->  1;0.000000000E+00
DISARM
:OUTP?                         ->  0
:FREQ 1500 KHZ
:SYST:ERR?                     ->  -221,"Settings conflict;DELAY must leave >= WIDTH before the next pulse pair (DELAY <= 1/FREQ - 2 x WIDTH); max DELAY 466.667 ns"
:SYST:ERR?                     ->  0,"No error"
```

- `1003 NS` becomes 1000.000 ns: 150 steps of 6.667 ns. `101NS` becomes 100.000 ns (15 steps).
- 7000 Hz becomes 6999.860 Hz: the period is a whole number of steps (21429).
- `:OUTP:PEND?` gives the time until the pulses start, in seconds. `0` means that no start is
  pending. See [the hold-off](#arming-and-disarm).
- `:FREQ 1500 KHZ` is not accepted, because the delay of 1 µs is too long for it. The setting gives
  no reply, and its error goes into the error queue.
- One line can read many values: `:FREQ?;:PULS:WIDT?;DOUB:DEL?;:OUTP?;:DIAG:HARD?`.

## Commands

Words in square brackets are optional. `?` marks the query form. "Default" is the value after each
start and after `*RST`, if the row does not say something else.

### Pulse timing

| Command | Unit | Default | What it sets or returns |
|---|---|---|---|
| `[:SOURce]:FREQuency[:CW] <f>`, `...?` | Hz | 1000 | Pulse pairs per second |
| `[:SOURce]:PULSe:PERiod?` | s | – | The realized period (1/frequency). Query only. |
| `[:SOURce]:PULSe:WIDTh <t>`, `...?` | s | 100 ns | Length of both laser pulses |
| `[:SOURce]:PULSe:DOUBle:DELay <t>`, `...?` | s | 10 µs | Time from the start of the Laser 1 pulse to the start of the Laser 2 pulse. `0` makes them start together. |
| `[:SOURce]:PULSe:DOUBle[:STATe]?` | – | 1 | Always `1`: every period has a pulse pair. Query only. |
| `[:SOURce]:MARKer:WIDTh <t>`, `...?` | s | 2 µs | Length of the camera marker pulse. It starts with every Laser 1 pulse. Not used while the trigger source is `CH1`. |
| `[:SOURce]:SYNC:FREQuency?` | Hz | 1 MHz | The camera sync clock, read from the clock generator. Query only: the sync clock is fixed. |

The limits of these values are in [Timing](#timing).

### Laser outputs

| Command | Default | What it does |
|---|---|---|
| `:OUTPut[:STATe] ON`, `OFF`, `?` | `OFF` | `ON` arms the laser outputs. `OFF` disarms them. The camera trigger and J12 also carry pulses only while armed. The query returns `1` (armed) or `0`. See [Arming and DISARM](#arming-and-disarm). |
| `:ABORt` | – | Disarms, the same as `:OUTP OFF`. No query form. |
| `DISARM` | – | Not SCPI. Disarms at once, anywhere in the input. See [Arming and DISARM](#arming-and-disarm). |
| `:OUTPut:PENDing?` | – | Time in seconds until the laser pulses start (the hold-off). `0.000000000E+00` = no start is pending. |
| `:OUTPut:COMBine ON`, `OFF`, `?` | `OFF` | `OFF`: Laser 1 gets the CH1 pulse, Laser 2 the CH2 pulse. `ON`: **both** outputs get **both** pulses. Change it only while disarmed. See [Combined mode](#combined-mode). |

### Camera trigger commands

| Command | Unit | Default | What it sets or returns |
|---|---|---|---|
| `:OUTPut:TRIGger:SOURce MARKer`, `CH1`, `?` | – | `MARK` | What the camera trigger lines and J12 carry while armed: the marker, or a copy of the Laser 1 pulse. The query returns `MARK` or `CH1`. See [Trigger source](#trigger-source). |
| `:OUTPut:EXTSync:OFFSet <t>`, `...?` | s | 0 | Time of the J12 pulse after (+) or before (−) the camera trigger pulse. Range ±8 steps (±53.333 ns). Stored in flash: a restart and `*RST` do not change it. Change it only while disarmed. See [External Sync Out offset](#external-sync-out-offset). |
| `:OUTPut:EXTSync:CALibrate`, `...?` | – | – | Measures the time from the camera trigger to J12 and sets the offset. Both forms do the calibration. The query returns `<code>,<measured>,<offset>,<remaining>`; code `0` = done. Only while disarmed. It needs the 15 V supply. See [External Sync Out calibration](#external-sync-out-calibration). |
| `:OUTPut:EXTSync:STORed?` | – | – | `1` if the flash holds an offset and this offset is in use. `0` if the flash holds no offset (a board that was not calibrated), or a different one. |

### Pixel-reset gate commands

| Command | Unit | Default | What it sets or returns |
|---|---|---|---|
| `:PIXel:GATE OFF`, `ARMed`, `ALWays`, `?` | – | `OFF` | Hold the camera pixels in reset between pulse pairs: `OFF` never, `ARMed` while armed, `ALWays` also while disarmed. The query returns `OFF`, `ARM` or `ALW`. |
| `:PIXel:LEAD <t>`, `...?` | s | 10 µs | The pixels are released this long before each Laser 1 pulse starts |
| `:PIXel:LAG <t>`, `...?` | s | 100 µs | The pixels are reset again this long after the last laser pulse ends |
| `:PIXel:WINDow?` | s | – | Three values: the reset time per period, the start of the reset after the Laser 1 pulse starts, and the time per period in which the pixels are free. With the gate `OFF`: `0`, `0` and the period. Query only. |

See [Pixel-reset gate](#pixel-reset-gate).

### Common commands (IEEE 488.2)

| Command | What it does |
|---|---|
| `*IDN?` | Identification: `PiEBV,<board>,<board ID>,<firmware version>`. `<board>` is `Pico 2 W` or `Pico 2`. `<board ID>` is the unique ID of the RP2350 chip (from its OTP memory), in hexadecimal. The version is that of the git checkout from `git describe --always --dirty`: `-dirty` = tracked files had changes that were not committed (new files that were never added to git do not count); `unknown` = built without git. |
| `*RST` | Disarms and sets all pulse settings to their defaults. It does not change the External Sync Out offset, the Wi-Fi set-up, the error queue, the status registers or the echo switch. |
| `*CLS` | Clears the error queue and the standard event status register of this link |
| `*ESE <n>`, `*ESE?` | The standard event status enable register (0 to 255) |
| `*ESR?` | Reads the standard event status register, then clears it |
| `*SRE <n>`, `*SRE?` | The service request enable register (0 to 255; bit 6 is always 0) |
| `*STB?` | The status byte |
| `*OPC` | Sets bit 0 (OPC) of the standard event status register |
| `*OPC?` | Returns `1` at once: each command is complete when the firmware reads the next one |
| `*WAI` | Does nothing, for the same reason |
| `*TST?` | Returns `0`. The firmware has no self-test. |

The registers are described in [Status registers](#status-registers).

### System

| Command | What it does |
|---|---|
| `:SYSTem:ERRor[:NEXT]?` | Returns the oldest entry of this link's error queue and removes it: `<code>,"<text>"`. An empty queue gives `0,"No error"`. See [Errors](#errors). |
| `:SYSTem:ERRor:COUNt?` | The number of entries in the error queue |
| `:SYSTem:VERSion?` | `1999.0`, the SCPI version |
| `:SYSTem:ECHO ON`, `OFF`, `?` | Not SCPI. A reply to each setting and error, for use in a terminal. See [Echo for terminals](#echo-for-terminals). |
| `:SYSTem:HELP:HEADers?` | The list of all headers, as a definite-length block: `#` and one digit *n*, then *n* digits that give the length, then the text. The text has one header on each line, with `/qonly/` for a query only and `/nquery/` for a command without a query form. |

### Diagnostics

All are queries only.

| Command | Returns |
|---|---|
| `:DIAGnostic:HARDware?` | `"OK"`, or the problem of the hardware. See the texts below. |
| `:DIAGnostic:CLOCk[:FREQuency]?` | The processor clock in Hz: `150000000`, or `300000000` with the clock jumper |
| `:DIAGnostic:CLOCk:MODE?` | `"STANDARD"` (150 MHz); `"OVERCLOCK (jumper fitted)"`; or `"STANDARD (jumper fitted, overclock off: …)"` with the reason, for example a watchdog restart since power-up |
| `:DIAGnostic:VREG?` | The core voltage setting in volts: `1.100000000E+00` at 150 MHz, `1.300000000E+00` at 300 MHz |
| `:DIAGnostic:RESet:CAUSe?` | Why the board last restarted: `POWER_ON`, `WATCHDOG` (the firmware stopped and the watchdog restarted it), `SOFT`, `DEBUG`, `BROWNOUT`, `GLITCH`, `RUN_PIN` or `UNKNOWN` |
| `:DIAGnostic:RESet:RAW?` | The raw restart registers, as two decimal numbers: the watchdog reason register and the chip reset register (for bug reports) |
| `:DIAGnostic:WATChdog:RESets?` | Watchdog restarts since power-on |
| `:DIAGnostic:WATChdog:PERiod?` | The watchdog period in seconds (`3.000000000E+00`). If the firmware stops, the board restarts DISARMED after this time. While the radio chip starts (at power-up with Wi-Fi set up, and during `:SYST:COMM:WLAN ON`, `OFF` and `CLEar`) the period is 8 s; the query does not show that. |
| `:DIAGnostic:UPTime?` | Time since the board last started, in seconds (resolution 1 ms). A value smaller than the earlier value plus the time between the two reads shows a restart in between. |
| `:DIAGnostic:TXDRopped?` | Bytes of replies that were discarded because the host of this link did not read them. Each link has its own count. The count of the network link starts at 0 for each new host. |

Texts of `:DIAG:HARD?`:

| Text | Meaning |
|---|---|
| `outputs not started: …` | The pulse hardware did not start |
| `outputs stopped: …` | The pulse hardware did not load a setting. The next setting that loads clears it. |
| `Sync Out off: pio1 unavailable …` | Only the J12 output did not start. The pulse outputs run. |
| `the stored EXTSYNCOFFSET …`, `EXTSYNCOFFSET cannot be stored: …` | A problem of the [stored offset](#external-sync-out-offset). The pulse outputs run. |

If the board has more than one problem, the reply gives each text, with `; ` between them.

### Network link (Wi-Fi)

The settings work only over the Pico's USB cable (the serial port, or the control page at
`http://192.168.242.1/`), and only in the `pico2w` firmware image. The queries work on all links and
in both images. See [Wi-Fi set-up](#wi-fi-set-up).

| Command | What it does or returns |
|---|---|
| `:SYSTem:COMMunicate:WLAN[:STATe] ON`, `OFF` | `ON` joins the network now and at every power-up, and stores the set-up in flash. `OFF` switches the radio off, now and at power-up, and keeps the name and the passphrase in use. |
| `:SYSTem:COMMunicate:WLAN[:STATe]?` | `1` if the set-up in use switches the radio on (now and at power-up), else `0` |
| `:SYSTem:COMMunicate:WLAN:SSID "<name>"` | Gives the network name for the next `WLAN ON`. It also discards a passphrase given before. |
| `:SYSTem:COMMunicate:WLAN:SSID?` | The network name in use, or `""` |
| `:SYSTem:COMMunicate:WLAN:PASSword "<passphrase>"` | Gives the WPA2 passphrase for the next `WLAN ON`. `""` selects an open network. No query form: the passphrase is never shown. |
| `:SYSTem:COMMunicate:WLAN:SECurity?` | `WPA2` if the set-up in use has a passphrase, `NONE` for an open network |
| `:SYSTem:COMMunicate:WLAN:CLEar` | As `WLAN OFF`, and erases the name and the passphrase |
| `:SYSTem:COMMunicate:WLAN:LINK?` | The state of the link and a note: `<state>,"<note>"`. See the states below. |
| `:SYSTem:COMMunicate:WLAN:PENDing?` | `1` if a name or passphrase was given with `WLAN:SSID` or `WLAN:PASS` and is not in use yet, else `0` |
| `:SYSTem:COMMunicate:WLAN:SAVed?` | `1` if the set-up in use is the one that the board loads at power-up. `0` if it is not: the flash write was not done, and the next power-up uses what the flash holds. |
| `:SYSTem:COMMunicate:WLAN:MAC?` | The hardware address of the radio, for example `"28:CD:C1:00:00:01"`. `""` until the radio starts for the first time after power-up. |
| `:SYSTem:COMMunicate:WLAN:IPADdress?` | The address of the board on the Wi-Fi network, or `""` |
| `:SYSTem:COMMunicate:WLAN:RSSI?` | The received signal level in dBm, or `9.91E+37` (no value) |
| `:SYSTem:COMMunicate:WLAN:PORT?` | The TCP port of the network link: `4242` |
| `:SYSTem:COMMunicate:WLAN:CLIent?` | The address of the host that is connected to port 4242, or `""` |

States of `:SYST:COMM:WLAN:LINK?`:

| State | Meaning |
|---|---|
| `OFF` | The radio chip is off. The note can give a reason: `the stored set-up cannot be read: send it again, or :SYST:COMM:WLAN:CLE` after a power-up with a damaged record; `held off after a watchdog reset: send :SYST:COMM:WLAN ON, or power-cycle`; `the radio chip did not start`; `the TCP server did not start`. |
| `JOINING` | Not joined yet. The note can give a reason: `network not found`, `the network refused the passphrase`, `join failed`, `link lost`. The board tries again at intervals of 5 s to 20 s. |
| `DHCP` | Joined, no address yet |
| `CONNECTED` | Joined, with an address |
| `FAULT` | Note `the radio chip stopped answering: send :SYST:COMM:WLAN ON to start it again`. The board switched the radio chip off, and it stays off until `:SYST:COMM:WLAN ON` or a power cycle. |
| `UNAVAILABLE` | The `pico2` image (plain Pico 2, no radio). Note `firmware image for a Pico 2, which has no radio`. |

## Arming and DISARM

**Arming**

- **`:OUTP ON`** arms the laser outputs. The camera trigger and J12 start with them. `:OUTP ON`
  while already armed changes nothing. If the pulse hardware did not start, `:OUTP ON` is refused
  with error -240 and the reason.
- **The hold-off.** The pulses start only when one full pulse period (the longer of the old and new
  periods, at most 1 s) has passed since the last laser pulse, and not before 1 s after a restart
  of the board. So two laser pulses are never closer together than the set period.
  `:OUTP:PEND?` gives the time that is left.
- **A change of a pulse setting while armed** (frequency, width, delay, marker width, trigger source,
  pixel-reset gate) stops the pulses and starts them again after the same hold-off. A pulse in progress can be cut
  short. The outputs stay
  armed. Cameras get no trigger during the hold-off. A change that gives the same step counts (for
  example `:PULS:WIDT 100 NS` to `:PULS:WIDT 101 NS`) restarts nothing.
- **To trigger the cameras without the lasers,** open J11 first, then send `:OUTP ON`. J11 stops
  only the laser outputs. Send `DISARM` before you close J11 again.

**Disarming**

- **`DISARM`** (not SCPI, a safety extension). The six letters D-I-S-A-R-M, in any case and
  anywhere in the input, disarm the outputs at once:
  - The outputs go low when the firmware reads the `M`. The firmware does not wait for the end of
    the line. A pulse in progress is cut short.
  - Nothing else on that line runs: not the part before `DISARM`, and not the part after it, up to
    the end of the line.
  - A pending start is cancelled.
  - The letters also act inside a quoted text, for example in a Wi-Fi name.
  - `DISARM` gives no reply, unless the echo is on (`OK :OUTP 0 (DISARM)`). Send `:OUTP?` to make
    sure: `0` = disarmed.
  - The letters must be on one line: `DIS`, Enter, `ARM`, Enter does not disarm. It gives two
    -113 errors.
- **A slow host can delay `DISARM`.** `DISARM` also works when the host does not read the replies.
  But a host that reads its replies slowly, or not at all, can delay it by about 0.6 s (about
  1.2 s if the hosts of both links, USB and network, are slow). These times are from tests on a
  computer. They were not measured on a board. A radio fault can add more: see
  [the network limits](CONNECTING.md#limits).
- **`:OUTP OFF`**, **`:ABORt`** and **`*RST`** also disarm, when the firmware has read the end of
  their line. `:OUTP OFF` and `:ABORt` are never refused.
- **While disarmed,** the laser outputs, the camera trigger and J12 are held at 0 V. The 1 MHz sync
  clock keeps running, so the cameras stay synchronized. The one exception is the
  [External Sync Out calibration](#external-sync-out-calibration), which puts its own pulses on
  the camera trigger and J12.

## Timing

```
            |<------------------- period = 1/frequency ------------------->|
CH1  (J7)  _|‾‾‾‾|______________________________________________________________|‾‾‾‾|_
             width
CH2  (J8)  ____________|‾‾‾‾|__________________________________________________________
            |<-delay-->|
MARKER     _|‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾|____________________________________________|‾‾‾‾‾‾‾
             marker width
SYNC       _|‾|_|‾|_|‾|_|‾|_|‾|_|‾|_|‾|_|‾|_|‾|_|‾|_|‾|_ ... runs all the time, 1 MHz
```

A "step" is one 6.667 ns cycle of the 150 MHz clock. With the clock jumper fitted (300 MHz) a step
is 3.333 ns, and every limit given in steps is half as long in ns. The examples in this
documentation are for 150 MHz.

**Short names.** The error texts and the other pages use these names for the settings:

| Name | Setting |
|---|---|
| `FREQ` | `[:SOURce]:FREQuency` |
| `WIDTH` | `[:SOURce]:PULSe:WIDTh` |
| `DELAY` | `[:SOURce]:PULSe:DOUBle:DELay` |
| `MARKERWIDTH` | `[:SOURce]:MARKer:WIDTh` |
| `COMBINE` | `:OUTPut:COMBine` |
| `PIXGATE` | `:PIXel:GATE` |
| `PIXLEAD` | `:PIXel:LEAD` |
| `PIXLAG` | `:PIXel:LAG` |
| `TRIGSOURCE` | `:OUTPut:TRIGger:SOURce` |
| `EXTSYNCOFFSET` | `:OUTPut:EXTSync:OFFSet` |

**Limits.** The firmware checks each new value together with all other settings, after the rounding.
The error text gives the limit that applies.

| Setting | Minimum | Maximum |
|---|---|---|
| `FREQ` | 1 Hz | What the limits below permit |
| `WIDTH` | 3 steps (20.000 ns) | Half the period, from the `DELAY` limit. Also 1/FREQ − 13 steps. |
| `DELAY` | 0 | 1/FREQ − 2 × WIDTH. For a WIDTH of less than 13 steps (80.000 ns or less): 1/FREQ − WIDTH − 13 steps (86.667 ns). |
| `DELAY` with `:OUTP:COMB ON` | WIDTH + 1 step | As above |
| `MARKERWIDTH` | 3 steps (20.000 ns) | Half the period. For periods under 26 steps: 1/FREQ − 13 steps. |
| `EXTSYNCOFFSET` | −8 steps | +8 steps (±53.333 ns) |
| `PIXLEAD`, gate on | 13 steps (86.667 ns) | See `PIXLAG` |
| `PIXLAG`, gate on | 0 | PIXLEAD + DELAY + WIDTH + PIXLAG ≤ 1/FREQ − 3 steps |

- **A width of 16 ns or less is rejected,** not made longer.
- **A positive `EXTSYNCOFFSET`** makes the longest trigger pulse shorter: its steps are added to the
  13 steps in the limit of MARKERWIDTH (with `:OUTP:TRIG:SOUR CH1`: of WIDTH). This applies only to
  very short periods.
- **With `:OUTP:TRIG:SOUR CH1`** MARKERWIDTH is not used and its limits are not checked.
- **Highest frequency with the defaults:** about 98 kHz, because of the 10 µs delay. With a shorter
  delay, the 2 µs marker permits 250 kHz. Make MARKERWIDTH shorter to go higher.
- **The order of changes can matter.** To raise the frequency a lot, first make the delay, the pulse
  width and the marker shorter.

> **The firmware has no laser-driver limits.** It does not limit the pulse width or the duty for
> your laser driver. Stay within the ratings of the driver that you connect.

**Rounding.** The firmware rounds a time to whole nanoseconds, then to the nearest step. It rounds a
frequency to whole hertz, then to the nearest whole number of steps per period. The queries return
the rounded values. The External Sync Out offset is the exception: it is rounded one time, to the
nearest step.

**What the outputs do**

- **The Laser 2 pulse starts exactly DELAY after Laser 1,** to the step.
- **The marker** starts at the same time as every Laser 1 pulse. Each camera records it as a
  timestamp, which gives every pulse pair its own reference time. The marker is the default
  [camera trigger](#camera-trigger-and-external-sync-out).
- **The sync clock** is fixed at **1 MHz** and does not depend on the laser timing. The cameras that
  run as sync slave count their 1 µs timestamps on it.
- **Delay through the hardware:** the output driver of the board (U13) adds about 17 ns (up to
  27 ns) to both channels alike, so the time between the two pulses at J7/J8 is kept to within
  1–2 ns. Your laser drivers add their own delays.

How the limits follow from the pulse hardware is in the [design notes](design/FIRMWARE_HW.md#timing-limits).

## Combined mode

`:OUTP:COMB ON` sends the whole double pulse (the CH1 pulse, then the CH2 pulse exactly the delay
later) to **both** Laser 1 (J7) and Laser 2 (J8). Use it when one light source must make both
PIV flashes, or to fire two light sources together with the same double pulse. Each output
still drives one laser driver.

```
:OUTP:COMB ON;COMB?       ->  1
:OUTP:COMB OFF;COMB?      ->  0
```

- **Change it only while disarmed.** While armed, a change gives error -221 with
  `DISARM first: OUTPut:COMBine changes what both laser outputs carry`.
- **The delay must be at least one step (6.667 ns) longer than the pulse width,** for example
  106.667 ns or more at a width of 100 ns. The longest delay is the same as in the normal mode.
- **Each driver now gets two pulses per period:** check its own spacing and duty ratings. The
  firmware does not set limits for them.
- The timing is exactly as precise as in the normal mode.
- The monitor points follow: Pico pin 17 (GP13) and pin 16 (GP12) both show the double pulse.
- The camera trigger does not change: also with `:OUTP:TRIG:SOUR CH1`, the cameras and J12 get
  one pulse for each pair (the CH1 pulse).

## Camera trigger and External Sync Out

The firmware drives the camera trigger lines (GP11) and External Sync Out, J12 (GP9). **J12 always
carries the same pulse as the camera trigger:** the same source, the same width, and it runs and
stops at the same times. Both run only while armed, after the hold-off. While disarmed, both are at
0 V.

### Trigger source

`:OUTP:TRIG:SOUR` sets what the camera trigger lines and J12 carry:

| Setting | Default | The camera trigger and J12 carry |
|---|---|---|
| `:OUTP:TRIG:SOUR MARKer` | ✓ | The marker: one pulse of MARKERWIDTH for each pulse pair. It starts with the Laser 1 pulse. |
| `:OUTP:TRIG:SOUR CH1` | | A copy of the Laser 1 pulse: the same start, the same width (WIDTH), one pulse for each pulse pair |

```
:OUTP:TRIG:SOUR?          ->  MARK
:OUTP:TRIG:SOUR CH1;SOUR? ->  CH1
*RST
:OUTP:TRIG:SOUR?          ->  MARK
```

- **The setting is not stored.** Each start and `*RST` set `MARK`.
- **With `CH1`, set a WIDTH of 500 ns or more for Prophesee sensors:** they need a trigger pulse of
  500 ns or more, and the cameras get a pulse of WIDTH. The firmware does not check this.
- With `CH1`, the pulse on J12 is at most 50 % of the period, also in
  [combined mode](#combined-mode).
- A change back to `MARK` is checked against MARKERWIDTH and can be rejected with a `MARKERWIDTH`
  reason.
- You can change the source while armed. The change goes through the
  [hold-off](#arming-and-disarm).
- A value that is not `MARKer`, `CH1` or `DEFault` gives error -224 (`use MARKer or CH1`).

### External Sync Out offset

The J12 driver and the camera buffers have different delays, so the edge at J12 and the edge at
the cameras are some nanoseconds apart. `:OUTP:EXTS:OFFS` moves the J12 pulse to correct this.

The board can measure the difference and set the correction: send `:OUTP:EXTS:CAL?` one time for each
board ([External Sync Out calibration](#external-sync-out-calibration)). You can also set a value of
your own, before or after a calibration. The procedure for a new board is check 4 of the
[first-board checks](FIRST_BOARD_CHECKS.md#first-board-checks).

```
:OUTP:EXTS:OFFS -10 NS
:OUTP:EXTS:OFFS?          ->  -1.333333333E-08
:OUTP:EXTS:OFFS 60 NS
:SYST:ERR?                ->  -221,"Settings conflict;EXTSYNCOFFSET must be within +-8 cycles (+-53.333 ns)"
```

- **The value has a sign.** A positive value makes the J12 pulse later than the camera trigger
  pulse, and a negative value makes it earlier. The value is the time between the two edges at
  the Pico pins (GP9 minus GP11).
- **Rounding:** to the nearest step (6.667 ns; 3.333 ns at 300 MHz). You can send decimals:
  `-11.4 NS` becomes −13.333 ns (−2 steps). A value that is exactly between two steps goes to the
  step that is farther from 0: `-10 NS` is 1.5 steps and also becomes −2 steps.
- **Range:** ±8 steps after the rounding (±53.333 ns; ±26.667 ns at 300 MHz). So each value below
  8.5 steps (56.667 ns; 28.333 ns at 300 MHz) is accepted: `-56.6 NS` gives −8 steps. A value outside
  the range gives error -221.
- **Write the unit:** `-10 NS` or `-1E-8`. A value of more than 2.147 s (for example `-10`) gives
  error -222 (`the offset is a few cycles: give it in seconds or with a suffix, e.g. -10 NS`).
- **Change it only while disarmed.** While armed, or while a laser start is pending, the setting
  gives error -221 with
  `DISARM first: the flash write stops the command loop for a moment`.
- **The value is stored in flash.** It is a calibration of the board. A restart and `*RST` do not
  change it. A board that never got a value has the offset 0. `:OUTP:EXTS:OFFS DEF` sets 0.
- **Store it at 150 MHz.** With the clock jumper fitted (300 MHz) the new value is in use until
  power-off, and the setting gives error 101 (`Set-up not stored;flash is written only at the 150 MHz
  clock; remove the clock jumper to store it`). With the echo on, the `OK` line then ends in
  `not stored)`.
- The flash holds the value that you sent, not the steps. After a change of the clock jumper the
  firmware rounds the same value to the steps of the new clock.
- `:OUTP:EXTS:STOR?` gives `0` for a board that was not calibrated. This is not a fault:
  `:DIAG:HARD?` does not report it.

**Problems of the stored offset.** The board finds them at start. The error queue of the USB link gets
the error, and `:DIAG:HARD?` gives the same text until you set a value.

| Code | Text after the `;` | Offset in use |
|---|---|---|
| -222 | `the stored EXTSYNCOFFSET is outside +-8 cycles at this clock: 0 is used` | 0. Example: 40 ns stored at 150 MHz, then a start at 300 MHz. |
| -314 | `the stored EXTSYNCOFFSET cannot be read: 0 is used; send :OUTP:EXTS:OFFS again` | 0 |
| -314 | `the stored EXTSYNCOFFSET: the last write is damaged or did not finish, the value before it is used; send :OUTP:EXTS:OFFS again` | The value before the last write |
| -314 | `EXTSYNCOFFSET cannot be stored: …` | 0 at each start: this firmware build has no flash sector for the offset. A new offset gives error 101, and the text stays. |

### External Sync Out calibration

With `:OUTP:EXTS:CAL?` the board measures the time from the camera trigger to J12 and sets the
offset. You do not need an oscilloscope.

> **The cameras get trigger pulses during the calibration,** although the board is disarmed. This
> is the only such case. For approximately 0.2 s the camera
> trigger lines carry pulses at 2.3 MHz (4.7 MHz at 300 MHz). Each camera that records at this
> time puts trigger events in its data. Do the calibration before a measurement, not during
> one. J12 carries the same pulses: disconnect a device on J12 if these pulses can cause
> damage or a wrong start.

**Before you send it:**

1. Send `DISARM`.
2. Connect the 15 V USB-C PD charger to J17. The J12 driver needs the 12 V supply. (The detector
   uses the camera supply +VCAM, which has no switch.)
3. Use the 150 MHz clock (clock jumper J20 open). At 300 MHz the calibration works, but the board
   does not store the result (error 101), and the measuring range is smaller.

```
:OUTP:EXTS:CAL?           ->  0,1.070222900E-08,-1.333333333E-08,-2.631104000E-09
:OUTP:EXTS:OFFS?          ->  -1.333333333E-08
:OUTP:EXTS:STOR?          ->  1
```

In this example J12 was 10.702 ns later than the camera trigger. The board set the offset to
−13.333 ns (−2 steps). J12 is now 2.631 ns earlier than the camera trigger.

**The reply** has four values:

| Value | Meaning |
|---|---|
| code | `0`: the offset is set. Other values: the number of the error that the command put in the error queue. `:SYST:ERR?` gives the text. |
| measured | The time from the camera trigger to J12 with the offset 0, in seconds. Positive = J12 is later. |
| offset | The offset that is in use now (the same value as `:OUTP:EXTS:OFFS?`). After a failure this is the offset from before. |
| remaining | measured + offset: the time from the camera trigger to J12 that stays. After a calibration it is at most half a step (3.333 ns; 1.667 ns at 300 MHz). |

A value that does not exist is `9.91E+37`. After a failure, measured and remaining are
`9.91E+37`, except when the board measured the value but could not set the offset.

**The two forms.** `:OUTP:EXTS:CAL?` does the calibration and gives the reply. `:OUTP:EXTS:CAL`
does the same calibration and gives no reply. With the echo on, it gives one line:

```
:OUTP:EXTS:CAL  ->  OK :OUTP:EXTS:CAL 1.070222900E-08 (Sync Out measured 10.702 ns after the camera trigger; offset set to -13.333 ns, -2 cyc, stored; remaining -2.631 ns)
```

- **During the calibration** (approximately 0.2 s) the board does not read commands. The laser
  outputs stay off. After it, all your settings are in use again, and the camera trigger and J12 are
  at 0 V.
- **The cables are not in the measurement.** The board measures at its own outputs. If the cables to
  the cameras and to J12 have different delays, add the difference with `:OUTP:EXTS:OFFS`.
- **The accuracy was not measured on a board.** From a simulation, the offset after a calibration can
  be incorrect by −2.4 to +2.9 ns (to +3.6 ns with J21 in Hi-Z mode), plus the remaining value. For
  the first board, compare the result with an oscilloscope (check 4 of the
  [first-board checks](FIRST_BOARD_CHECKS.md#first-board-checks)).
- **Measuring range:** ±40 ns at 150 MHz and ±20 ns at 300 MHz. Outside this range the command gives
  error -340. At 300 MHz a board with a slow J12 driver can be outside the range: then remove the
  clock jumper J20 and calibrate at 150 MHz.
- **Calibrate again after a change of J22** (camera voltage) **or J21** (J12 level).

How the board measures is in the [design notes](design/FIRMWARE_HW.md#self-calibration-of-the-offset).

**Errors of the calibration.** After each of them (but not after 101) the offset and all settings are
as before.

| Code | Text after the `;` | Cause |
|---|---|---|
| -221 | `DISARM first: the calibration puts its own pulses on the camera trigger and Sync Out` | The board is armed, or a laser start is pending |
| -221 | `MARKERWIDTH must fit in the period (… with this EXTSYNCOFFSET) …` or `WIDTH must fit in the period with this EXTSYNCOFFSET …` | The board measured the value, but the new offset does not fit with your settings (only with periods of some 10 steps). The reply gives the measured value. Set a longer period or a shorter pulse, and send the command again. |
| -240 | `outputs not started: …`, `Sync Out off: …`, `pulse state machines could not be loaded` | The pulse hardware or the J12 output does not run (see `:DIAG:HARD?`) |
| -241 | `no Sync Out pulse: 15 V supply missing?` | The detector sees the camera trigger, but no pulse from the J12 driver. The 15 V charger is not connected, or the 12 V supply is not good, or the J12 driver has a fault. |
| -241 | `no phase detector signal on GP26: a Rev 3 board with camera power (+VCAM) is needed` | The detector gives no signal: +VCAM is off, or the detector has a fault |
| -340 | `out of range: Sync Out is more than 6 cycles (40.000 ns) later than the camera trigger` (or `earlier`; `20.000 ns` at 300 MHz) | The time is outside the measuring range. Do the calibration at 150 MHz. If the error stays, the board has a fault. |
| -340 | `the phase detector voltage is at the top of the ADC range (GP26)` | The voltage on GP26 is too high: a fault of the detector circuit |
| -340 | `the phase detector response is not a V shape (two straight arms): check the Sync Out driver and GP26` | The measured voltages do not agree with a detector that works: noise, an open connection, or a fault of the detector or of the J12 driver |
| 101 | `flash is written only at the 150 MHz clock; …` and the other texts of `:OUTP:EXTS:OFFS` | Not an error: the offset is set and in use, but it is not in flash. The code in the reply is `0`. |

## Pixel-reset gate

PiEBV can hold the pixels of every camera in reset **between pulse pairs**, like a shutter. The
pixels are free from the lead time (`:PIX:LEAD`) before the Laser 1 pulse until the lag time
(`:PIX:LAG`) after the last laser pulse. They are held in reset for the rest of each period. This
removes background and noise events between pairs, and every pair starts from pixels that were
just reset.

```
            pair k                                        pair k+1
CH1     ____|‾|______________________________________________|‾|______
CH2     _________|‾|______________________________________________|‾|_
TDRSTN  ‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾|__________________________|‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾   (low = pixels in reset)
                   |<------>|                          |<------>|
                    PIX:LAG      pixels in reset         PIX:LEAD
```

(`TDRSTN` is the pixel-reset pin of the camera.)

| Setting | Default | Meaning |
|---|---|---|
| `:PIX:GATE OFF` | ✓ | Off: the pixels are never held in reset |
| `:PIX:GATE ARMed` | | Reset between pulse pairs **while armed**; off while disarmed |
| `:PIX:GATE ALWays` | | Reset between pulse pairs **always**, also while disarmed (for bench tests without lasers) |
| `:PIX:LEAD <t>` | 10 µs | The pixels are released this long before each Laser 1 pulse starts (at least 13 steps, 86.667 ns, while the gate is on) |
| `:PIX:LAG <t>` | 100 µs | The pixels are reset again this long after the last laser pulse ends |

```
:FREQ 2000;:PIX:GATE ALW
:PIX:WIND?                    ->  3.799000000E-04,1.101000000E-04,1.201000000E-04
:PIX:GATE ARM;GATE?           ->  ARM
:PIX:LAG 50 US;LAG?           ->  5.000000000E-05
```

- **Find the lead and lag times by experiment.** The time that the sensor needs to settle after a
  reset, and the time for which its events keep arriving after a flash, are not published. Start
  with long times (the defaults), look at the event stream, then make them shorter.
- **The window must fit in the period:** lead + delay + width + lag ≤ 1/frequency − 3 steps. The
  error text gives the longest lag that fits.
- **The first pulse pair after a start has no reset before it.** Every later pair has one.
- `:PIX:WIND?` gives the result. In the example (period 500 µs, default lead and lag times): 380 µs
  of reset, starting 110.1 µs after CH1 (delay 10 µs + width 0.1 µs + lag 100 µs), and 120.1 µs free.
- **PiEBV is the only source of the pixel reset.** The board has no reset input. With
  `:PIX:GATE OFF` the cameras run freely.
- A pixel reset also puts a timestamp (trigger channel 1) into the event stream of each camera,
  when the trigger channel is enabled in the camera software.

## Wi-Fi set-up

These commands set up the [network link](CONNECTING.md#network-wi-fi) of a Pico 2 W. The settings
work **only over the Pico's USB cable**: on the serial port, or in the console of the control page at
`http://192.168.242.1/`. From the network they give error -203. The queries work on all links. A
network host can read the set-up, but not the passphrase.

```
:SYST:COMM:WLAN:SSID "Lab Network"
:SYST:COMM:WLAN:PASS "correct horse"
:SYST:COMM:WLAN:PEND?                  ->  1
:SYST:COMM:WLAN ON
:SYST:ERR?                             ->  0,"No error"
:SYST:COMM:WLAN:LINK?;IPAD?            ->  CONNECTED,"";"192.168.1.37"
```

With the echo on, the replies are:

```
:SYST:COMM:WLAN:SSID "Lab Network"  ->  OK :SYST:COMM:WLAN:SSID "Lab Network" (not in use yet: send :SYST:COMM:WLAN:PASS if it has a passphrase, then :SYST:COMM:WLAN ON)
:SYST:COMM:WLAN:PASS "correct horse" -> OK :SYST:COMM:WLAN:PASS (set; not in use yet: send :SYST:COMM:WLAN ON)
:SYST:COMM:WLAN:PASS ""             ->  OK :SYST:COMM:WLAN:PASS (none: open network; not in use yet: send :SYST:COMM:WLAN ON)
:SYST:COMM:WLAN ON                  ->  OK :SYST:COMM:WLAN 1 ("Lab Network", WPA2, stored)
:SYST:COMM:WLAN OFF                 ->  OK :SYST:COMM:WLAN 0 ("Lab Network", WPA2, stored)
:SYST:COMM:WLAN:CLE                 ->  OK :SYST:COMM:WLAN:CLE
```

For an open network, the `OK` line has `open` in place of `WPA2`.

**Order**

- `WLAN:SSID` and `WLAN:PASS` only collect the name and the passphrase. `WLAN ON` uses them.
  `WLAN OFF` and `WLAN:CLEar` discard them. Each of the three also discards them when it is refused,
  for all reasons. If something was discarded, the error text ends in
  `(what was sent with WLAN:SSID / WLAN:PASS is discarded)`.
- `:SYST:COMM:WLAN:PEND?` gives `1` while a name or passphrase waits for `WLAN ON`.
- **Send `WLAN:PASS` after `WLAN:SSID`.** `WLAN:SSID` starts the name without a passphrase, also when
  the name is the one in use. `WLAN:SSID "<name>"`, then `WLAN ON`, joins an **open** network with
  that name.
- `WLAN:PASS "<passphrase>"`, then `WLAN ON` (with no `WLAN:SSID`) changes the passphrase of the
  network in use. `WLAN ON` alone joins the network in use again, for example after `WLAN OFF`.
- `WLAN ON` with no name given and none in use gives error -221
  (`no network name: send :SYST:COMM:WLAN:SSID first`).

**Results**

- `WLAN ON` means that the join started, not that it is complete. Send
  `:SYST:COMM:WLAN:LINK?` to see the result.
- `:SYST:COMM:WLAN:SSID?` and `:SYST:COMM:WLAN:SEC?` give the set-up that is now in use. `NONE`
  means an open network.
- Error 101 (`Set-up not stored;…`) after `WLAN ON`, `OFF` or `CLEar` means that the set-up is in
  use but not in flash. The text gives the reason, for example
  `flash is written only at the 150 MHz clock; remove the clock jumper to store it` or
  `the flash write failed`. `:SYST:COMM:WLAN:SAV?` then gives `0`. With the echo on, the `OK`
  line of `ON` and `OFF` ends in `not stored)`.

**Refusals**

- `WLAN ON`, `OFF` and `CLEar` are refused while armed or while a laser start is pending:
  error -200, `DISARM first: the radio start and the flash write stop the command loop for a
  moment`.
- `WLAN ON` gives error -200 with `the radio chip did not start` or
  `the TCP server did not start` (no memory for the network server). The radio is then off.
  `WLAN ON` tries again.
- `WLAN ON`, `OFF` and `CLEar` take longer than the other commands (up to some seconds; not measured).
  No command, `DISARM` included, is read in that time.
- In the `pico2` image each Wi-Fi setting gives error -241.

**Text rules**

- The name is 1 to 32 bytes: 32 ASCII characters, or fewer with letters outside ASCII. It must be
  UTF-8 text (plain ASCII is UTF-8) without control characters (a tab included) and without the
  characters that change the writing direction. Spaces are part of the name, also at the start
  and at the end.
- The passphrase is 8 to 63 printable ASCII characters, or `""` for an open network.
- The name and the passphrase cannot contain the letters `disarm` in sequence, in any case: the
  firmware reads them as `DISARM` and discards the line.
- A text that is not in quotes gives error -104. A quote inside the text that is not doubled
  gives error -151. A text that does not obey the rules above gives error -222 with the reason.

## Echo for terminals

`:SYST:ECHO ON` is not SCPI. It makes the firmware reply to each setting and each error, for use
in a terminal:

- A setting that is accepted replies `OK <header> <realized value>`, with a hint for people in
  brackets: `OK :PULS:DOUB:DEL 1.000000000E-06 (1000.000 ns, 150 cyc)`.
- An error replies `ERR <code>,"<text>"`: `ERR -113,"Undefined header;FOO"`.
- Queries reply as without the echo.
- The echo switch is for each link. It is off at start, and off for each new host of the network
  link and for each request of the control page. On the USB serial port it stays as it is when a
  program closes the port. `*RST` does not change it.
- With the echo on, each error also goes into the error queue. The `ERR` line always shows the
  error itself. Send `*CLS` from time to time, or the queue fills up with -350.

```
:SYST:ECHO ON              ->  OK :SYST:ECHO 1
:PULS:DOUB:DEL 1003 NS     ->  OK :PULS:DOUB:DEL 1.000000000E-06 (1000.000 ns, 150 cyc)
:PULS:WIDT 101 NS          ->  OK :PULS:WIDT 1.000000000E-07 (100.000 ns, 15 cyc)
:FREQ 15                   ->  OK :FREQ 1.500000000E+01 (15.000 Hz, period 10000000 cyc)
:OUTP:COMB ON              ->  OK :OUTP:COMB 1 (CH1 + CH2 on LASER 1 and LASER 2)
:OUTP:TRIG:SOUR CH1        ->  OK :OUTP:TRIG:SOUR CH1 (camera trigger and Sync Out: a copy of the CH1 pulse, only while armed)
:OUTP:TRIG:SOUR MARK       ->  OK :OUTP:TRIG:SOUR MARK (camera trigger and Sync Out: the marker, only while armed)
:OUTP:EXTS:OFFS -10 NS     ->  OK :OUTP:EXTS:OFFS -1.333333333E-08 (-13.333 ns, -2 cyc, stored)
:PIX:GATE ARM              ->  OK :PIX:GATE ARM (pixels reset between pulse pairs while armed)
:OUTP ON                   ->  OK :OUTP 1 (laser pulses start after a 999871 us hold-off)
DISARM                     ->  OK :OUTP 0 (DISARM)
FOO                        ->  ERR -113,"Undefined header;FOO"
:SYST:ECHO OFF
```

- `cyc` is the realized value in clock steps ("cycles").
- The `(laser pulses start after …)` part shows only while a start (the hold-off) is pending.
  Otherwise `:OUTP ON` replies `OK :OUTP 1`.
- `:OUTP OFF` and `:ABOR` reply `OK :OUTP 0`. `*RST`, `*CLS`, `*OPC` and `*WAI` reply `OK` and
  their name.
- `:SYST:ECHO OFF` gives no reply, because the echo is off when the firmware writes it.

## Syntax rules

The syntax is that of IEEE 488.2 and SCPI.

### Program messages

- A line is one program message. End it with LF, CR or CR+LF.
- A line can have up to 255 characters. A longer line is discarded completely, and error -363
  goes into the error queue.
- Backspace and DEL erase the previous character, so you can edit a line in a raw terminal.
- One line can hold more than one command. Put `;` between them:
  `:FREQ 15;:PULS:WIDT 100 NS`.

### Links

- The links are the USB serial port, TCP port 4242 and the control page. The settings and the arm
  state are the same for all links. A reply goes only to the link that sent the command.
- Each link has its own error queue, status registers and echo switch. Each new host on port 4242
  and each request of the control page starts with an empty queue, all registers at 0 and the echo
  off.

### Headers

- Each command has a header, such as `:SOURce:PULSe:WIDTh`. The words of a header are joined by
  `:`.
- Each word has a long form and a short form. The short form is the part in capital letters:
  `PULSe` or `PULS`, `WIDTh` or `WIDT`. Other abbreviations are not permitted: `PUL` gives error
  -113.
- Upper case and lower case are the same: `puls:widt?` works.
- A word in square brackets is optional: `[:SOURce]:FREQuency[:CW]` accepts `:FREQ`,
  `:SOUR:FREQ`, `:FREQ:CW` and `:SOURce:FREQuency:CW`.
- A query ends in `?`, directly after the header: `:FREQ?`. A query gives a reply.
- A setting has the header, a space, then the value: `:FREQ 15`. A setting gives no reply, unless
  the [echo](#echo-for-terminals) is on.
- Common commands start with `*` (for example `*IDN?` and `*RST`).

### The current path

The second and later commands of a line can use the current path, as SCPI specifies:

- A header that starts with `:` starts from the root of the command tree.
- After a header such as `:PULS:WIDT`, the current path is `:PULS`. A header without a leading
  `:` then starts there: `:PULS:WIDT?;DOUB:DEL?` reads `:PULS:WIDT?` and `:PULS:DOUB:DEL?`.
- After a header that names a node which has commands below it, used in its default form (for
  example `:OUTP ON` for `:OUTP:STAT ON`), the current path is that node: `:OUTP ON;COMB?` reads
  `:OUTP:COMB?`.
- If a header is not found below the current path, the firmware tries it from the root. Thus
  `:PULS:WIDT?;FREQ?` works.
- A common command (`*...`) does not change the current path.
- `:PULS:DOUB:DEL?;WIDT?` gives error -113, because there is no `:PULS:DOUB:WIDT` and no `:WIDT`.
  Write `:PULS:DOUB:DEL?;:PULS:WIDT?`.

### Values

- **Times are in seconds and frequencies in hertz.** A number without a suffix is in these
  units: `:PULS:WIDT 100` asks for 100 s and gives error -222. Write `:PULS:WIDT 100 NS` or
  `:PULS:WIDT 1E-7`.
- A number can have a sign, a decimal point and an exponent: `0.002`, `2E-6`, `+1.5E3`.
  Hexadecimal and other bases are not accepted.
- Suffixes (upper or lower case, a space before them is optional):

  | For | Suffixes |
  |---|---|
  | Times | `S`, `MS`, `US`, `NS`, `PS` |
  | Frequencies | `HZ`, `KHZ`, `MHZ` (mega, as SCPI specifies for hertz), `MAHZ` (mega), `GHZ` |

- `DEFault` sets the default value of that setting: `:PULS:WIDT DEF`.
- `MINimum` and `MAXimum` are not supported. They give error -224.
- A time or frequency can be from 0 to 4294967295 ns (4.29 s) or Hz. Only the External Sync Out
  offset (`:OUTP:EXTS:OFFS`) can be negative.
- The values are rounded: see [Timing](#timing).
- Boolean values: `ON`, `OFF`, `1` or `0`. A number is rounded, and any value that is not 0 is
  `ON`.
- Text values (the Wi-Fi name and passphrase) must be in double quotes or single quotes:
  `"Lab Network"` or `'Lab Network'`. To put the quote character in the text, write it two
  times: `"Lab ""A"" Net"`.

### Replies

- A query returns the **realized** value: the value that the hardware makes, after the rounding
  to clock steps.
- Times and frequencies come back in the SCPI NR3 form, with 10 significant digits, in seconds
  or hertz: `1.000000000E-07` is 100 ns. Whole numbers come back without a decimal point. Text
  comes back in double quotes. Fixed words (such as `ARM`, `POWER_ON` or `CONNECTED`) come back
  without quotes.
- `9.91E+37` means "no value" (SCPI "not a number").
- The replies to all queries of one line come back on one line, separated by `;`:
  `:FREQ?;:PULS:WIDT?` gives `1.000000000E+03;1.000000000E-07`.
- Each reply line ends in CR+LF.
- The firmware sends nothing that was not asked for: no greeting at start, and no reply to a
  setting (unless the [echo](#echo-for-terminals) is on).

## Status registers

Each [link](#links) has its own registers. They follow IEEE 488.2.

**Standard event status register** (`*ESR?` reads and clears it; `*ESE` sets its enable mask):

| Bit | Value | Name | Set when |
|---|---|---|---|
| 0 | 1 | OPC | `*OPC` was sent |
| 2 | 4 | QYE | An error -400 to -499 occurred (the firmware has no such errors now) |
| 3 | 8 | DDE | An error -300 to -399, or a positive error number (101), occurred |
| 4 | 16 | EXE | An execution error (-200 to -299) occurred |
| 5 | 32 | CME | A command error (-100 to -199) occurred |
| 7 | 128 | PON | The board started (USB serial port only). Read it with `*ESR?` to know that the board restarted since the last read. |

**Status byte** (`*STB?`; `*SRE` sets its enable mask):

| Bit | Value | Name | Set when |
|---|---|---|---|
| 2 | 4 | EAV | The error queue of this link is not empty |
| 5 | 32 | ESB | A bit of the standard event status register is set that is also set in `*ESE` |
| 6 | 64 | MSS | A bit of the status byte is set that is also set in `*SRE` |

- The board has no service request line: read the status byte with `*STB?`.
- `*CLS` clears the error queue and the standard event status register. It does not change
  `*ESE` and `*SRE`.

```
*ESR?            ->  128
*ESE 32;*SRE 32
FOO
*STB?            ->  100
```

(`*STB?` gives 100 = 4 + 32 + 64: an error is in the queue, the CME bit is set and enabled in
`*ESE`, and the ESB bit is enabled in `*SRE`.)

## Errors

An error does not give a reply (unless the echo is on). It goes into the error queue of the link
that sent the command, and sets a bit of the standard event status register. Read the queue with
`:SYST:ERR?`, one entry at a time, oldest first:

```
FOO
:FREQ 0
:SYST:ERR:COUN?;:SYST:ERR?;:SYST:ERR?;:SYST:ERR?
    ->  2;-113,"Undefined header;FOO";-221,"Settings conflict;value must be > 0";0,"No error"
```

- The text is the SCPI error text, then `;` and the detail. A double quote in the detail becomes
  a single quote.
- The queue holds 8 entries. When it is full, the newest entry becomes `-350,"Queue overflow"`
  (and `*ESR?` bit 3, DDE, is set), and later errors are lost until you read the queue or send
  `*CLS`.
- An error in the structure of a command ends the rest of the line: errors -102, -103 and -113,
  error -151 for a missing closing quote, and error -108 for more than four values. The commands
  before it ran.
- All other errors end only their own command. The next command of the line runs. For example,
  `:FREQ 0;:FREQ?` gives the frequency, and error -221 goes into the queue.
- After a restart, a problem of the pulse hardware is in the error queue of the USB link as error
  -240. `:DIAG:HARD?` gives the same reason.

| Code | Text | When |
|---|---|---|
| 0 | `No error` | The queue is empty |
| -102 | `Syntax error` | A header that does not start with a letter, or no space between the header and its value (`:FREQ=5`) |
| -103 | `Invalid separator` | A value is missing before or after `,` (`:FREQ 5,`) |
| -104 | `Data type error` | A number is needed, but the value is a word (`:PULS:WIDT abc`); a text is needed, but the value is not in quotes |
| -108 | `Parameter not allowed` | Too many values, or a value after a query (`:FREQ? 5`) |
| -109 | `Missing parameter` | A setting without its value (`:FREQ`) |
| -113 | `Undefined header` | Not a command (the detail gives the header); a query of a command that has no query form (`:ABOR?`); a setting of a query only (`:PULS:PER 1`) |
| -121 | `Invalid character in number` | Characters after a number that are not a suffix (`:FREQ 1 2`) |
| -131 | `Invalid suffix` | A suffix of the wrong unit or an unknown suffix (`:PULS:WIDT 10K`, `:PULS:WIDT 5 HZ`) |
| -138 | `Suffix not allowed` | A suffix on a value that has no unit (`*ESE 5 HZ`) |
| -151 | `Invalid string data` | A text without its closing quote, or with a quote inside that is not doubled |
| -200 | `Execution error` | A Wi-Fi `WLAN ON`, `OFF` or `CLEar` that was refused (see [Wi-Fi set-up](#wi-fi-set-up)); `*RST` when the defaults did not load |
| -203 | `Command protected` | A Wi-Fi setting that did not come over the Pico's USB cable |
| -221 | `Settings conflict` | A setting that does not fit together with the other settings (the reasons are below); `:OUTP:COMB` or `:OUTP:EXTS:OFFS` changed while armed; `:OUTP:EXTS:CAL` while armed; `WLAN ON` without a network name |
| -222 | `Data out of range` | A negative time (only `:OUTP:EXTS:OFFS` accepts one); a time longer than 4.29 s or a frequency above 4.29 GHz; a number too large or too long for the parser; `:OUTP:EXTS:OFFS` of more than 2.147 s; `*ESE` or `*SRE` outside 0 to 255; a Wi-Fi name or passphrase that does not obey the [text rules](#wi-fi-set-up); at start (USB link), a stored [offset](#external-sync-out-offset) that is outside the range of the present clock |
| -224 | `Illegal parameter value` | `MIN` or `MAX`; a boolean that is not `ON`, `OFF` or a number; a pixel gate that is not `OFF`, `ARMed` or `ALWays`; a trigger source that is not `MARKer` or `CH1` |
| -240 | `Hardware error` | `:OUTP ON` refused because the pulse hardware did not start or did not load a setting; a problem of the pulse hardware or of the J12 output at start (USB link); `:OUTP:EXTS:CAL` when the pulse hardware or the J12 output does not run |
| -241 | `Hardware missing` | A Wi-Fi setting in the `pico2` image (no radio); `:OUTP:EXTS:CAL` when the [phase detector](#external-sync-out-calibration) gives no response (for example no 15 V supply) |
| -314 | `Save/recall memory lost` | At start (USB link): a problem of the stored [External Sync Out offset](#external-sync-out-offset) |
| -340 | `Calibration failed` | `:OUTP:EXTS:CAL` measured a response that it cannot use ([details](#external-sync-out-calibration)) |
| -350 | `Queue overflow` | The error queue was full |
| -363 | `Input buffer overrun` | A line longer than 255 characters. The whole line is discarded. |
| 101 | `Set-up not stored` | Not an error: the new Wi-Fi set-up or the new External Sync Out offset is in use, but it is not in flash. The detail gives the reason. |

**Reasons of error -221 for the pulse settings.** The detail names the limit with the short
names of [Timing](#timing). The setting that you changed is not always the one named in the
reason: for example, `:PULS:DOUB:DEL 1 US;:FREQ 600 KHZ` with the default 2 µs marker width
gives a `MARKERWIDTH` reason for the `:FREQ` setting.

| Detail | Meaning |
|---|---|
| `value must be > 0` | A frequency of 0 Hz (also after the rounding to whole hertz, for example 0.4 Hz) |
| `WIDTH realizes below the 3-cycle minimum (20.000 ns)` | WIDTH of 16 ns or less (the same text with `MARKERWIDTH` for the marker width) |
| `DELAY must leave >= WIDTH before the next pulse pair (DELAY <= 1/FREQ - 2 x WIDTH); max DELAY … ns` | DELAY too long for the period at this WIDTH |
| `WIDTH too long for the period: 2 x WIDTH must fit in 1/FREQ` | WIDTH longer than half the period |
| `DELAY + WIDTH must fit in the period (DELAY <= 1/FREQ - WIDTH - 13 cycles); max DELAY … ns` | The same as the `DELAY must leave` reason, for a WIDTH of less than 13 steps |
| `WIDTH does not fit in the period (WIDTH <= 1/FREQ - 13 cycles)` | The period is too short for a WIDTH of less than 13 steps |
| `COMBINE needs DELAY > WIDTH so the two pulses stay separate (min DELAY … ns)` | In combined mode, DELAY not longer than WIDTH |
| `DISARM first: OUTPut:COMBine changes what both laser outputs carry` | `:OUTP:COMB` changed while armed |
| `MARKERWIDTH must be <= half the period (2 x MARKERWIDTH <= 1/FREQ); max MARKERWIDTH … ns` | MARKERWIDTH longer than half the period, for example after a higher frequency. The 50 % limit protects J12 against a shorted cable. |
| `MARKERWIDTH must fit in the period (MARKERWIDTH <= 1/FREQ - 13 cycles); max MARKERWIDTH … ns` | The same, for periods under 26 steps. With a positive External Sync Out offset the number is 13 + the offset in steps, and the text has `cycles with this EXTSYNCOFFSET`. |
| `WIDTH must fit in the period with this EXTSYNCOFFSET (WIDTH <= 1/FREQ - … cycles); max WIDTH … ns` | With `:OUTP:TRIG:SOUR CH1` and a positive External Sync Out offset, the J12 pulse does not fit in the period. The number is 13 + the offset in steps. |
| `EXTSYNCOFFSET must be within +-8 cycles (+-53.333 ns)` | `:OUTP:EXTS:OFFS` rounds to more than 8 steps: the value is 8.5 steps or more (at 300 MHz the text has `+-26.667 ns`) |
| `DISARM first: the flash write stops the command loop for a moment` | `:OUTP:EXTS:OFFS` sent while armed or while a laser start is pending |
| `DISARM first: the calibration puts its own pulses on the camera trigger and Sync Out` | `:OUTP:EXTS:CAL` sent while armed or while a laser start is pending |
| `PIXLEAD realizes below the 13-cycle minimum (86.667 ns)` | With the pixel-reset gate on, PIXLEAD too short |
| `PIXLEAD + DELAY + WIDTH + PIXLAG must leave >= 3 cycles of pixel reset in 1/FREQ; max PIXLAG … ns` | With the pixel-reset gate on, the window does not fit in the period |
| `PIXLEAD + DELAY + WIDTH leave no time to reset the pixels in 1/FREQ: lower PIXLEAD or FREQ` | The same, when no PIXLAG fits |
| `FREQ out of range` | The frequency is so high that the period rounds to 0 steps (above 300 MHz at the 150 MHz clock) |
| `pio0 unavailable` | The pulse hardware did not start (`:DIAG:HARD?`) |
| `pulse state machines could not be loaded` | The pulse hardware did not take settings that passed every check. This should never occur: the pulse outputs stop, the lasers are disarmed, and `:OUTP ON` is refused until a later setting loads (`:DIAG:HARD?`) |

**Other texts**

- `ERR busy: another host is connected` is not SCPI. A second connection to TCP port 4242 gets this
  line, and the board closes the connection. See [TCP port 4242](CONNECTING.md#tcp-port-4242).
