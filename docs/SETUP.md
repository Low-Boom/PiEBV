# Hardware setup

This page tells you how to set up the board: the step-by-step procedure, the first-board checks, the
jumpers, the External Sync Out connector J12, how to seat the Pico, and the power supply. This page
is part of the PiEBV documentation. The overview and the list of all pages are in the
[README](../README.md).

You need: the assembled board, a Pico 2 W, a micro-USB **data** cable (some cables only charge), a
USB-C PD charger that offers 15 V (30 W or more) with a USB-C cable, jumper shunts, and a scope
with 50 Ω inputs (or 50 Ω feed-through terminators).

1. **Build and load the firmware** (first time only):
   ```
   pio run                       # builds .pio/build/pico2w/firmware.uf2
   ```
   Do this with the Pico out of the board (or with J17 unplugged, since J17 also powers the Pico).
   Hold the **BOOTSEL** button on the Pico while plugging its USB cable into your computer. A drive
   named `RP2350` appears. Copy `firmware.uf2` onto it: the drive disappears and the Pico starts
   the firmware. (Later updates can use `pio run -t upload`; see
   [Building from source](FIRMWARE_BUILD.md#building-from-source).)
2. **Seat the Pico,** components up, USB toward the left edge ([details](#seating-the-pico)).
3. **Set the jumpers:** J18 and J19 on **1-2** (50 Ω outputs, for the LDP-V). Leave **J11 empty**
   for now, so the lasers stay off, and **J20 empty** (the rated 150 MHz clock). The camera
   trigger has no jumper: after each start its source is the marker, and it runs only while ARMED
   ([camera trigger source](#jumpers)).
4. **Power up:** the charger into J17, and the Pico's micro-USB into your computer.
5. **Open a serial terminal** on the Pico's port ([how](CONNECTING.md#usb-serial)) and turn on local echo,
   because the firmware does not echo what you type. (Or use the [web GUI](CONNECTING.md#web-gui): its console
   takes the same commands.) Type `*IDN?` and press Enter. The reply starts with `PiEBV,`. Then
   read the settings, the arm state and the hardware state on one line:
   ```
   :FREQ?;:PULS:WIDT?;DOUB:DEL?;:MARK:WIDT?;:OUTP:COMB?;:OUTP?;:DIAG:HARD?
   ```
   You should see (frequency in Hz, times in s, `0` = disarmed):
   ```
   1.000000000E+03;1.000000000E-07;1.000000000E-05;2.000000000E-06;0;0;"OK"
   ```
6. **Set your timing,** for example 15 pulse pairs per second, 100 ns wide, 10 µs apart. Then
   read the error queue and the realized values:
   ```
   :FREQ 15;:PULS:WIDT 100 NS;DOUB:DEL 10 US
   :SYST:ERR?                    ->  0,"No error"
   :FREQ?;:PULS:WIDT?;DOUB:DEL?  ->  1.500000000E+01;1.000000000E-07;1.000000000E-05
   ```
   A setting gives no reply. Put the suffix (`NS`, `US`) after each time: a number without a
   suffix is in seconds. Send `:SYST:ECHO ON` first if you want a reply to each setting
   ([echo](COMMANDS.md#echo-for-terminals)).
7. **Check the laser outputs with no laser connected.** With J18 and J19 on 1-2, connect J7 and J8
   to the scope with **50 Ω termination**. Fit J11 on **1-2**, then type `:OUTP ON`. Within one
   pulse period (at most 1 s) you should see:
   - pulses from 0 V to about 4.8 V;
   - the J8 pulse starting exactly the delay (`:PULS:DOUB:DEL`) after the J7 pulse.

   Type `DISARM`: both outputs must drop to 0 V.
8. **Connect the equipment.** Plug in the laser drivers (J7, J8) and the cameras (J1–J6; one camera
   first, see the [first-board checks](#first-board-checks)). Then send `:OUTP ON` to run, and
   `DISARM` when you're done.

Settings are **not saved**. Every restart brings back the defaults (frequency 1000 Hz, pulse width
100 ns, delay 10 µs, marker width 2 µs and the marker as the camera trigger source); `*RST` does
the same without a restart. The only stored pulse setting is the offset of J12
(`:OUTP:EXTS:OFFS`): it is a calibration of the board, and `*RST` does not change it. The 1 MHz
sync clock is fixed. The lasers start DISARMED.

## First-board checks

The design hasn't been proven on real hardware yet, so check every newly assembled board. The full
list, with exact test points, is under
[First-board checks](FIRST_BOARD_CHECKS.md#first-board-checks).

1. **Before the first power-up on J17,** with nothing plugged in, check with a multimeter for solder
   bridges on the fine-pitch parts (J17, U16, U17, and U20 with its 0.5 mm pitch): `VBUS_PD` must not be shorted to GND, CC1
   or CC2 (at J17 and U14), +5V_PD and +5V must not be shorted to GND (at U16), and U17's input must
   not be shorted to its output. Also check that J17's four metal shell legs are soldered.
2. **Supply voltages,** with the charger on J17: `VBUS_PD` at C12 about 15 V (with the charger you
   will actually use), +12V at C17 between 11.54 and 12.05 V, and `LASER_PWR_OK` (U13 pins 1 and 8)
   about 12 V.
   - **Fan start-up,** if you use a fan on J23: confirm that the selected fan starts at the lowest
     and the highest input (about 14.2 V and 15.75 V), cold and warm. If it does not start, use a
     fan with a lower rated current.
3. **Laser outputs,** J18/J19 on 1-2, into a 50 Ω-terminated scope with no driver connected:
   - pulses from 0 V to 4.53–5.14 V;
   - CH2 exactly the delay after CH1 (`:PULS:DOUB:DEL 13 NS` should give 13.3 ns);
   - the first pulse after `:OUTP ON` is full width;
   - 0 V after `DISARM` and after a full restart; and, while ARMED and pulsing, 0 V once J17 is
     unplugged, with no stray pulse while it is plugged back in;
   - then J18/J19 on 2-3 with the scope at 1 MΩ: 0 V to 4.55–5.08 V, with at most ~5 % overshoot at
     the end of the longest cable you will use. Put the shunts back on the mode you need afterwards.
   - **External Sync Out (J12),** J21 on 1-2, same 50 Ω scope: a 0 V to 4.53–5.14 V pulse of
     the marker width (`:MARK:WIDT`) with every period while ARMED (with the default
     trigger source, `:OUTP:TRIG:SOUR MARK`), and 0 V after `DISARM`; J21 on 2-3 at 1 MΩ:
     4.55–5.08 V. J11 can be open for this check. Then send `DISARM` and let the board
     calibrate the offset of J12 to the camera trigger: send `:OUTP:EXTS:CAL?`
     ([check 4](FIRST_BOARD_CHECKS.md#first-board-checks)).
4. **Camera signal level, before any camera is connected:** with J22 open, measure the test pad
   `VCAM` (TP8) with a meter. It must be 1.76–1.84 V and the white `3V3` LED dark. With a shunt on
   J22 it must be about 3.3 V and the LED lit. Take the shunt off again for IDS cameras. Do not
   connect an IDS camera if the pad is not at 1.8 V with J22 open.
5. **Status LEDs:** `12V OK` lit with the 15 V charger; `ARMED` lit only when ARMED with J11 on 1-2
   and `12V OK` lit; `L1`, `L2` and `SYNC` flash with the pulses.
6. **Cameras:** with **one** camera connected, measure pixel reset, trigger and sync at the camera
   end of the harness, and confirm the camera is not driving pin 5 (it must be a sync slave). The
   trigger runs only while ARMED: open J11, so that the lasers stay off, and send `:OUTP ON`. The
   series resistors are on the board (R52–R69), so this check is a measurement only. Only
   then connect all six.

## Jumpers

J11 is numbered 1-2-3 from **left to right**. J18, J19 and J21 stand upright between the
large resistors and the BNCs: J18's and J21's pin 1 is at the top, J19's at the bottom. Pin 1 always
has the square pad.

| Jumper | Board label | Shunt on 1-2 | Shunt on 2-3 | No shunt |
|---|---|---|---|---|
| **J11** laser enable | `ON` … `OFF` | **Lasers enabled** (the firmware must also be ARMED) | Lasers off | Lasers off (fail-safe) |
| **J18** Laser 1 output mode | `50Ω` by pins 1-2, `HiZ` by 2-3 | **50 Ω mode** (normal, for the LDP-V) | Hi-Z mode | Wrong for everything: always fit a shunt |
| **J19** Laser 2 output mode | as J18 | as J18 | as J18 | as J18 |
| **J21** External Sync Out mode | as J18 | **50 Ω mode** (normal) | Hi-Z mode | as J18 |
| **J20** clock jumper (2 pins) | `CLOCK JUMPER` · `OPEN = 150 MHz` · `FIT = 300 MHz (OVERCLOCK)` | Shunt fitted: 300 MHz overclock (soak-test the Pico first) | – | **150 MHz, the rated clock** (normal) |
| **J22** camera signal level (2 pins) | `CAMERA I/O LEVEL (J22)` · `OPEN = 1V8  IDS` · `SHUNT = 3V3  EVK4` | Shunt fitted: **3.3 V** on all six camera ports (Prophesee EVK4). The blue LED `3V3` is lit. | – | **1.8 V** (IDS cameras; normal) |

**J11 — laser enable and E-stop.** Labelled `LASER INTERLOCK: ON = 1-2` and
`E-STOP: NC SWITCH ACROSS 1-2`. For an emergency-stop switch, take the shunt off and wire a
**normally-closed** switch across pins 1 and 2. Closed, the lasers are enabled (if also ARMED and
powered). Pressing the switch **or** breaking its cable opens the circuit and turns the lasers off,
so the stop is fail-safe.

**J22 — camera signal level.** J22 sets the level of the Sync, Trigger and pixel-reset lines on
**all six** camera ports. Open, the level is 1.8 V, which the IDS cameras need. With a shunt, the
level is 3.3 V, which the Prophesee EVK4 needs. **3.3 V can destroy the 1.8 V inputs of an IDS
camera:** fit the shunt only when no IDS camera is connected, and do not use IDS and EVK4 cameras
together. The white LED marked `3V3` next to J22 is lit when the level is 3.3 V: look at it before
you connect a camera. Before you connect an IDS camera, also measure the test pad `VCAM` (TP8)
with a meter: it must be 1.8 V with J22 open. Change J22 with the power off. An EVK4 camera needs the
[EVK4 harness](EVK4_HARNESS.md); it has no pixel-reset input, so `:PIX:GATE` has no effect on it.
The harness has no resistors: the series resistors are on the board.

**Camera trigger source — a command, not a jumper.** A Rev 3 board has no trigger jumper. The
command `:OUTP:TRIG:SOUR` sets what the trigger input of all six cameras and External Sync Out
(J12) carry ([command reference](COMMANDS.md#camera-trigger-and-external-sync-out)):
- `:OUTP:TRIG:SOUR MARK` (the default after each start and after `*RST`): the marker. It rises
  with every Laser 1 pulse and has its own width (`:MARK:WIDT`, 2 µs by default).
- `:OUTP:TRIG:SOUR CH1`: a copy of the Laser 1 pulse. The cameras need a
  trigger pulse of at least 500 ns, so this is only dependable with a pulse width
  (`:PULS:WIDT`) of 500 ns or more. The firmware does not check this.
- Both run only while ARMED. To trigger the cameras without the lasers, open J11 first, then send
  `:OUTP ON`.
- The setting is not stored: send it again after each restart.
- A Rev 2 board has the jumper J10 for this: 2-3 is the marker, 1-2 is the Laser 1 pulse. Keep
  J10 on 2-3 with this firmware (see the [README](../README.md)).

**J18 / J19 — laser output mode.** Labelled `LASER 1 OUT` / `LASER 2 OUT`, with `50Ω` and `HiZ`
next to the pin pairs.
- **1-2, 50 Ω mode:** about 4.8 V (4.53–5.14 V) into a 50 Ω input. Use it for the PicoLas LDP-V and
  anything else with a 50 Ω input.
- **2-3, Hi-Z mode:** about 4.8 V (4.55–5.08 V) into a high-impedance input. The output is matched
  to 50 Ω coax, so even a long cable to an unterminated input gives a clean edge (at most ~5 %
  overshoot into a scope's 1 MΩ ∥ 15 pF).
  Use it for TTL or 5 V CMOS inputs, scopes at 1 MΩ and other instruments that don't terminate.
- **The wrong mode** gives the wrong voltage (see the table under [Safety](SAFETY.md#in-detail)): an LDP-V on
  Hi-Z mode sees 2.3–2.6 V and won't fire, and a 5 V logic input on 50 Ω mode sees ~12 V, which can
  damage it. Don't use Hi-Z mode as a way to keep a laser off: J11 is the interlock.
- The two jumpers are independent, so one output can drive an LDP-V and the other a logic input. The
  firmware can't see them, and the pulse timing is the same in both modes.

**J20 — clock jumper (300 MHz overclock).** A 2-pin header right of the Pico, below the J14 row.
Pin 1 (square pad, the lower pin) goes to GP10 through R29 (1 kΩ, which protects GP10 if a
program drives it), pin 2 is GND. A shunt on J20, read at every start (power-up or reset),
runs the Pico at 300 MHz instead of 150 MHz, so every time setting has 3.333 ns steps instead of
6.667 ns. That is twice the chip's rated speed: soak-test each Pico first, as described in
[Hardware.md](../Hardware.md#clock-jumper-j20-300-mhz-overclock). No shunt (the default) is the
rated 150 MHz. After any watchdog restart the Pico stays at 150 MHz until it is power-cycled.
`:DIAG:CLOC?` gives the clock, and `:DIAG:CLOC:MODE?` gives the clock mode.

## J12 — External Sync Out

**The same pulse as the camera trigger, for other equipment.** The firmware drives J12 from its
own Pico pin (GP9) with the pulse of the camera trigger: with every marker
(`:OUTP:TRIG:SOUR MARK`), or with every Laser 1 pulse (`:OUTP:TRIG:SOUR CH1`). It pulses only
while ARMED, also with J11 open. It is built like a laser output, so the levels are the same:

- **J21 on 1-2 (50 Ω mode):** about 4.8 V (4.53–5.14 V) into a 50 Ω input.
- **J21 on 2-3 (Hi-Z mode):** about 4.8 V (4.55–5.08 V) into a high-impedance input, from a ~50 Ω
  source, so long cables don't overshoot.
- It needs the 15 V charger on J17; on the Pico's USB alone J12 stays at 0 V.
- J12 and the cameras' trigger are offset by a fixed delay: J12 passes a 12 V driver, the camera
  trigger lines pass the camera buffers. The simulation gives typically about +11 ns (J12
  later), and from −9 to +28 ns from part to part. **Calibrate it once on each board**, if your instrument must line
  up with the cameras to better than ~30 ns. A Rev 3 board measures the delay itself. You do
  not need an oscilloscope:
  1. Connect the 15 V charger to J17 and switch the camera power on. Use the 150 MHz clock
     (clock jumper J20 open). The board must be DISARMED.
  2. Send `:OUTP:EXTS:CAL?`. The reply is `<code>,<measured>,<offset>,<remaining>`, for example
     `0,1.070222900E-08,-1.333333333E-08,-2.631104000E-09`: J12 was 10.702 ns late, the board
     set the offset to −13.333 ns, and J12 is now 2.631 ns early.
  3. Code `0` means that the offset is set and stored in flash. Another code is an error:
     send `:SYST:ERR?` and see [Troubleshooting](TROUBLESHOOTING.md#troubleshooting).

  The calibration takes approximately 0.2 s. **During this time the cameras get trigger pulses
  at 2.3 MHz, and J12 carries the same pulses, although the board is DISARMED.** Do it before a
  measurement, not during one.
- The offset has steps of 6.667 ns (range ±53.333 ns; with the 300 MHz clock jumper, steps of
  3.333 ns, range ±26.667 ns). After the calibration the rest is at most half a step.
- The calibration measures on the board: at the output of the camera trigger buffer and at the
  output of the J12 driver. The cables are not in the measurement. If the cable on J12 and the
  camera cables have different delays, add the difference by hand with `:OUTP:EXTS:OFFS`
  (RG-58: approximately 5.05 ns for each metre).
- The accuracy of the calibration is a design estimate from a simulation: approximately
  ±6 ns at 150 MHz (±7 ns with J21 in Hi-Z mode). It is not yet measured on a board. If
  your instrument needs a better accuracy, compare with an oscilloscope
  (check 4 of the [first-board checks](FIRST_BOARD_CHECKS.md#first-board-checks)).
- Calibrate again after a change of J21 or J22. You can always set a value of your own with
  `:OUTP:EXTS:OFFS`; details are in the
  [command reference](COMMANDS.md#external-sync-out-calibration).
- One device per output, no BNC tee, and don't short it (see [Safety](SAFETY.md#safety)).

The board has no pixel-reset input any more: PiEBV alone controls the camera pixel reset
([`:PIX:GATE`](COMMANDS.md#pixel-reset-gate)).

## Seating the Pico

Fit a **Raspberry Pi Pico 2 W** (or a plain Pico 2, which needs the `pico2` firmware image) with
pin headers into the two horizontal sockets, J15 (top row) and J14 (bottom row). Seat it
**components up, with its micro-USB connector at the left edge**, next to the label
`CONTROL / PROGRAM — PICO MICRO-USB`. Pico pin 1 then goes into pad 1 of J14: the left end of the
bottom row, at the pin-1 mark. **Fitted the other way round, it can be
destroyed** (the board's 5 V would land on one of its signal pins).

Fit the Pico before connecting any camera: without it, the camera sync and reset lines are
undefined.

## Power

| Plugged in | What works |
|---|---|
| **J17 (15 V charger) + Pico USB** | Everything. This is the normal set-up. |
| Pico USB only | Commands, and sync, trigger (while ARMED) and pixel reset to the cameras. **The laser outputs stay off** (no 12 V supply for the board's output driver); the `12V OK`, `ARMED`, `L1`, `L2` and `SYNC` LEDs stay dark. |
| J17 only | The board runs, DISARMED, with the fixed 1 MHz sync clock running. There is no serial link, so it can't be armed, and the cameras and J12 get no trigger. |

**Charger:** a USB-C PD charger that offers **15 V**. In practice that means any PD charger rated
30 W or more. With a 5 V or 9 V-only charger the board still runs, but the laser outputs stay off.

**Cooling fan:** J23 (marked `J23  FAN 12V`, `0.2 A MAX`) supplies one 2-wire 12 V DC fan of 40 mm, 200 mA
maximum. Pin 1 (`+`) is 12 V and pin 2 (`-`) is ground. The fan runs when the charger on J17 gives
15 V. The firmware does not control the fan.

- On a 5 V-only charger the fan gets about 3 V and normally does not turn. On a 9 V or 12 V
  charger setting it gets about 7 V or 10 V and turns slowly.
- J23 is the same 2-pin header type as the jumpers J20 and J22. It has no key.
- **Do not fit a shunt on J23.** A shunt shorts the fan supply to ground.
- Connect the fan with the correct polarity (`+` = pin 1).
- A fan near the 200 mA limit can need more current to start than it draws when it runs. If the
  fan does not start, use a fan with a lower rated current
  (see [Fan supply](design/POWER.md#fan-supply-u24-j23)).

**To restart the board,** unplug both J17 and the Pico's USB cable. Unplugging just one doesn't
restart it, and neither does closing the serial port.
