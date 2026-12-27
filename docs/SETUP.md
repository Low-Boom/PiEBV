# Hardware setup

This page takes you from a box of parts to a board that gives pulses. Read the
[safety rules](SAFETY.md) first. The list of all pages is in the [README](../README.md).

**Is the board newly built?** This page is for a board that works. Do the
[first-board checks](FIRST_BOARD_CHECKS.md) also: check 5 (solder bridges) before step 4, and the
other checks before step 9.

## What you need

- the assembled board, and a Raspberry Pi Pico 2 W with pin headers;
- a micro-USB **data** cable (some cables only charge);
- a USB-C PD charger that offers 15 V (in practice 30 W or more), with a USB-C cable;
- four jumper shunts (one more for EVK4 cameras);
- a scope with 50 Ω inputs, or with 50 Ω feed-through terminators, and a multimeter;
- a computer with a browser. To build the firmware it also needs Python and Git.

Put the board in front of you with the Pico sockets at the top left. All connectors are on the two
short edges and along the bottom:

```
             +------------------------------------------------------------+
 Pico USB    |= Pico 2 W, in J15 (top row)       J22 (level)      J18 J7 =|  Laser 1 (BNC)
 = CONTROL   |  and J14 (bottom row)                                      |
             |= TP3 (1 MHz scope)  J20 (clock)                    J19 J8 =|  Laser 2 (BNC)
             |                              J11 (laser enable)            |
             |                                                   J21 J12 =|  External Sync Out (BNC)
             |                                                       J17 =|  USB-C = POWER ONLY
             |  J1   J2   J3   J4   J5   J6   (camera ports)   J23 (fan)  |
             +------------------------------------------------------------+
```

(Not to scale. The status LEDs are near the top edge.)

## Set up the board

1. **Get the firmware.** Download the built image [`piebv_pico2w.uf2`](../firmware/piebv_pico2w.uf2).
   For a plain Pico 2 (no radio, no control page), use [`piebv_pico2.uf2`](../firmware/piebv_pico2.uf2).
   To build the image yourself, see [Building from source](FIRMWARE_BUILD.md#building-from-source).
2. **Load the firmware,** with the Pico out of the board. (If it is in the board, unplug J17 first:
   J17 also powers the Pico.) Hold the **BOOTSEL** button on the Pico while you connect its USB cable
   to the computer. A drive named `RP2350` appears. Copy the image to it. The drive disappears
   and the Pico starts the firmware. Disconnect the cable.
3. **Seat the Pico and set the jumpers and switches.**
   - Seat the Pico with its components up and its USB connector at the left edge
     ([details](#seating-the-pico)).
   - Set J18, J19 and J21 to **1-2** (50 Ω outputs, for the LDP-V), and verify the actuator with a meter.
   - J11: **empty**. The lasers then stay off.
   - J20: **OFF** (150 MHz, the rated clock).
   - J22: **empty** (1.8 V camera signals).
   - Connect no laser driver and no camera.
4. **Connect the power and the computer:** the charger to J17, and the Pico's micro-USB to the
   computer. The green LED `12V OK` comes on. If it stays dark, the charger does not give 15 V.
5. **Open the control page:** type `http://192.168.242.1/` in a browser. The header shows the identity
   of the board and `DISARMED`. The card *Arming* shows *Hardware* `OK`.

   The second way is a serial terminal: open the Pico's serial port with local echo on
   ([how](CONNECTING.md#usb-serial)), and type `*IDN?` and Enter. The reply starts with `PiEBV,`. The
   console at the bottom of the page and the terminal take the same commands. To read the default
   settings, the arm state and the hardware state on one line, send:
   ```
   :FREQ?;:PULS:WIDT?;DOUB:DEL?;:MARK:WIDT?;:OUTP:COMB?;:OUTP?;:DIAG:HARD?
   ```
   The reply is (frequency in Hz, times in s, `0` = disarmed):
   ```
   1.000000000E+03;1.000000000E-07;1.000000000E-05;2.000000000E-06;0;0;"OK"
   ```
6. **Set your timing.** Example: 15 pulse pairs per second, 100 ns wide, 10 µs apart. In the card
   *Timing settings*, type `15` in *Pair rate*, `100ns` in *Pulse width* and `10us` in *Δt*, and click
   **Apply**. The page shows the values that the hardware makes, or the reason for a refusal. With
   commands:
   ```
   :FREQ 15;:PULS:WIDT 100 NS;DOUB:DEL 10 US
   :SYST:ERR?                    ->  0,"No error"
   :FREQ?;:PULS:WIDT?;DOUB:DEL?  ->  1.500000000E+01;1.000000000E-07;1.000000000E-05
   ```
   A command that sets a value gives no reply. Put the suffix (`NS`, `US`) after each time: in a
   command, a number without a suffix is in seconds.
7. **Check the laser outputs with no laser connected.** Connect J7 and J8 to the scope with **50 Ω
   termination**. Fit J11 on **1-2**. Click **ARM** two times within 3 s (or send `:OUTP ON`). The
   red LED `ARMED` comes on. Within one pulse period (at most 1 s) you must see:
   - pulses from 0 V to about 4.8 V on both outputs;
   - the J8 pulse exactly the set delay after the J7 pulse.

   Click **DISARM** (or press Esc, or send `DISARM`). Both outputs must go to 0 V and stay there.
8. **Open J11.** If you use J12, set J21 for your equipment, and J22 with the power off ([jumpers and switches](#jumpers-and-switches)), then
   [calibrate J12](#calibrate-j12), before you connect other equipment.
9. **Connect the laser drivers.** Set J18 and J19 for the input of each driver
   ([output mode](#output-mode-j18-j19-j21)). Connect one driver to J7 and one to J8.
10. **Connect the cameras.**
    1. Set each camera to **sync slave** in its software.
    2. Use a harness with wires 2, 3, 4, 5 and 7 only (header pin *n* = camera pin *n*), without
       resistors. For EVK4 cameras, use the [EVK4 harness](EVK4_HARNESS.md) and set
       [J22](#camera-signal-level-j22) first.
    3. For IDS cameras, make sure that the white LED `3V3` is dark, and measure the test pad `VCAM`
       (TP8) against `GND` (TP9) with a meter: it must be 1.8 V.
    4. Connect **one** camera and make sure that it gets the sync clock and the trigger. (To send the
       trigger without the lasers, keep J11 open and arm.) Send `DISARM`. Then connect the others.
11. **Run.** Make sure that the page shows `DISARMED`. Set your timing, fit J11 on 1-2 and arm. Send `DISARM` when you are done.

To use the page from another computer, set up [Wi-Fi](CONNECTING.md#network-wi-fi).

**Settings are not saved.** Each restart brings back the defaults: 1000 Hz, pulse width 100 ns, delay
10 µs, marker width 2 µs, and the marker as the camera trigger source. `*RST` does the same without a
restart. Only two things are stored: the offset of J12, which is a calibration of the board, and the
Wi-Fi set-up. `*RST` does not change them.

**To restart the board,** unplug both J17 and the Pico's USB cable. One of them alone keeps the board
running, and closing the serial port or the page does not restart it.

**To load new firmware later,** send `DISARM`, then use `pio run -t upload`, or repeat step 2.

## Jumpers and switches

Pin 1 always has the square pad. J11 is numbered 1-2-3 from **left to right**. On Rev 4, pin 1 of
J18, J19 and J21 is at the top. J20 pin 1 is at the bottom. Verify each slide-switch actuator with a
meter before power; do not leave a switch between positions.

| Part | Board label | Position 1-2 | Position 2-3 | Open / other |
|---|---|---|---|---|
| **J11** laser enable | `ON` … `OFF` | Shunt: **lasers enabled** (the firmware must also be ARMED) | Shunt: lasers off | Lasers off (fail-safe) |
| **J18** Laser 1 output mode | `50Ω` by pins 1-2, `HiZ` by 2-3 | Switch: **50 Ω mode** (normal, for the LDP-V) | Switch: Hi-Z mode | Not permitted; verify with a meter |
| **J19** Laser 2 output mode | as J18 | as J18 | as J18 | as J18 |
| **J21** External Sync Out mode | as J18 | Switch: **50 Ω mode** (normal) | Switch: Hi-Z mode | as J18 |
| **J20** clock DIP switch (2 pins) | `ON = 300 MHz` · `OFF = 150 MHz` | **ON: 300 MHz overclock** | – | **OFF: 150 MHz, the rated clock** (normal) |
| **J22** camera signal level (2 pins) | `CAMERA I/O LEVEL (J22)` · `OPEN = 1V8  IDS` · `SHUNT = 3V3  EVK4` | Shunt: **3.3 V** on all six camera ports | – | **1.8 V** (IDS cameras; normal) |

J23 looks like a 2-pin jumper, but it is the fan supply: **do not fit a shunt on J23.**

### Laser enable and E-stop (J11)

Labelled `LASER INTERLOCK: ON = 1-2` and `E-STOP: NC SWITCH ACROSS 1-2`. For an emergency-stop
switch, take the shunt off and wire a **normally-closed** switch across pins 1 and 2. While the switch
is closed, the lasers are enabled (if also ARMED and powered). Pressing the switch **or** breaking its
cable turns the lasers off, so the stop is fail-safe. J11 does not stop the camera trigger and J12.

### Output mode (J18, J19, J21)

J18 sets J7 (Laser 1), J19 sets J8 (Laser 2) and J21 sets J12 (External Sync Out). They are
independent. The firmware cannot see them, and the pulse timing is the same in both modes.

| Switch position | Mode | Use it for | Into a 50 Ω input | Into a high-impedance input |
|---|---|---|---|---|
| **1-2** | 50 Ω | The PicoLas LDP-V, or any 50 Ω input | **about 4.8 V** (4.53–5.14 V), correct | about 12 V: can damage a 5 V logic input |
| **2-3** | Hi-Z | TTL or 5 V CMOS inputs, a scope at 1 MΩ, instruments without termination | about 2.5 V (2.3–2.6 V): too low to fire an LDP-V | **about 4.8 V** (4.55–5.08 V), correct |
| none / between positions | – | nothing: set a valid switch position | about 3.5 V | about 12 V |

Verify the actuator contact direction with a meter before power.

In Hi-Z mode the output is matched to 50 Ω coax, so a long cable to an input without termination gives
a clean edge (at most about 5 % overshoot). Do not use Hi-Z mode to keep a laser off: J11 is the
interlock.

### Camera signal level (J22)

J22 sets the level of the sync, trigger and pixel-reset lines on **all six** camera ports: open for
1.8 V (IDS cameras), a shunt for 3.3 V (Prophesee EVK4).

- **3.3 V can destroy the 1.8 V inputs of an IDS camera.** Fit the shunt only when no IDS camera is
  connected, and do not use IDS and EVK4 cameras together.
- Change J22 with the power off.
- The white LED `3V3` beside J22 is lit when the level is 3.3 V. Look at it before you connect a
  camera. Before you connect an IDS camera, also measure `VCAM` (TP8): it must be 1.8 V.
- An EVK4 camera needs the [EVK4 harness](EVK4_HARNESS.md). It has no pixel-reset input, so `:PIX:GATE`
  has no effect on it.

### Clock (J20)

The J20 DIP switch set to ON runs the Pico at 300 MHz, so the time settings have steps of 3.333 ns
instead of 6.667 ns. That is twice the rated speed of the chip: first do the soak test with each Pico
([clock switch](../Hardware.md#clock-switch-j20-300-mhz-overclock)).

- The board reads J20 only at a start (power-up or reset). `:DIAG:CLOC:MODE?` gives the mode in use.
- After a watchdog restart the Pico stays at 150 MHz until you power-cycle the board.
- At the outputs, use a pulse width of 20 ns or more, also at 300 MHz (30 ns or more if the driver chip is
  an older one: the type is not known). A shorter pulse can be lost.
- At 300 MHz the board does not store the J12 offset or the Wi-Fi set-up. Store them at 150 MHz.

### Camera trigger source (a command, not a jumper)

*Camera trigger and Sync Out* on the page, or `:OUTP:TRIG:SOUR`, sets the pulse that the six camera
trigger lines and J12 carry ([reference](COMMANDS.md#camera-trigger-and-external-sync-out)):

- `MARK` (the default after each start): the marker. It rises with every Laser 1 pulse and has its own
  width (`:MARK:WIDT`, 2 µs by default).
- `CH1`: a copy of the Laser 1 pulse. The cameras need a trigger pulse of at least 500 ns: use this
  only with a pulse width of 500 ns or more. The firmware does not check it.

Both run only while ARMED. To trigger the cameras without the lasers, open J11 first, then arm.

## J12 — External Sync Out

J12 gives the pulse of the camera trigger to other equipment. It pulses only while ARMED, also with
J11 open. J21 sets the [output mode](#output-mode-j18-j19-j21).

- It needs the 15 V charger on J17. On the Pico's USB alone, J12 stays at 0 V.
- Connect one device, without a BNC tee, and do not short it.

### Calibrate J12

J12 and the camera trigger have different delays on the board. The difference is different for each
board: up to about 30 ns, from a simulation. The board measures and corrects it. Do this once for
each board, and again after a change of J21 or J22.

> **The cameras and J12 get pulses at 2.3 MHz during the calibration (about 0.2 s), although the board
> is DISARMED.** Do not do it during a measurement. Disconnect equipment on J12 that these pulses can
> damage or start.

1. Connect the 15 V charger (`12V OK` lit). J20 must be OFF. The board must be DISARMED.
2. Click **Calibrate Sync Out** in the card *Timing settings*, or send `:OUTP:EXTS:CAL?`.
3. The page shows the measured time, the offset that the board set, and the time that remains (at most
   half a step, 3.333 ns). The command gives the same values in seconds, after a code:
   ```
   0,1.070222900E-08,-1.333333333E-08,-2.631104000E-09
   ```
   Here J12 was 10.702 ns late, the board set the offset to −13.333 ns, and J12 is now 2.631 ns early.
4. Code `0` means that the offset is set. The page then shows *stored in flash*, and `:OUTP:EXTS:STOR?`
   gives `1`. For another code, send `:SYST:ERR?` and see [Troubleshooting](TROUBLESHOOTING.md#j12-external-sync-out).

- The accuracy is about ±6 ns (±7 ns with J21 in Hi-Z mode), from a simulation. It is not measured on
  a board. If you need better, compare with a scope ([check 4](FIRST_BOARD_CHECKS.md#check-4-external-sync-out-j12)).
- The cables are not in the measurement. If the cable on J12 and the camera cables have different
  delays (RG-58: about 5.05 ns for each metre), add the difference with `:OUTP:EXTS:OFFS`
  ([reference](COMMANDS.md#external-sync-out-offset)).

## Seating the Pico

Fit a **Raspberry Pi Pico 2 W** with pin headers into the two horizontal sockets, J15 (top row) and
J14 (bottom row). A plain Pico 2 also fits, with the `pico2` firmware image: it has no Wi-Fi and no
control page.

- Seat it **components up, with its micro-USB connector at the left edge**, next to the label
  `CONTROL / PROGRAM — PICO MICRO-USB`. Pico pin 1 goes into pad 1 of J14: the left end of the bottom
  row, at the pin-1 mark.
- **Fitted the other way round, it can be destroyed:** the 5 V supply of the board is then on one of
  its signal pins.
- Fit the Pico before you connect a camera. Without it, the camera sync and reset lines are not
  defined.

## Power

| Plugged in | What works |
|---|---|
| **J17 (15 V charger) + Pico USB** | Everything. This is the normal set-up. |
| Pico USB only | The page, the commands, and sync, trigger (while ARMED) and pixel reset to the cameras. **The laser outputs and J12 stay off,** and the LEDs `12V OK`, `ARMED`, `L1`, `L2` and `SYNC` stay dark. |
| J17 only | The board runs, DISARMED, with the 1 MHz sync clock. You can arm it only over Wi-Fi, if that is set up. |

**Charger:** a USB-C PD charger that offers **15 V**, in practice any PD charger of 30 W or more. With
a charger that gives only 5 V or 9 V the board runs, but the laser outputs stay off.

**Cooling fan (optional):** J23 supplies one 2-wire 12 V DC fan of 40 mm, 200 mA maximum. Pin 1 (`+`,
the bottom pin) is 12 V and pin 2 (`-`) is ground. The header has no key: connect the fan with the
correct polarity. The fan runs when the charger gives 15 V. The firmware does not control it. If a fan
does not start, use a fan with a lower rated current.
