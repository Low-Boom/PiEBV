# PiEBV design: signals

This page gives the analysis of the signal chains of the Rev 4 board. The track lengths and gaps are in
[REROUTE.md](REROUTE.md). Rev 3 simulation results must be rerun before they are used for Rev 4.
Back to: [hardware reference](../../Hardware.md) · [design notes index](../DESIGN_NOTES.md)

**Contents:** [Camera signal chains](#camera-signal-chains) ·
[Why the sync clock is 1 MHz](#why-the-sync-clock-is-1-mhz) · [Trigger source](#trigger-source) ·
[Pixel reset](#pixel-reset-pico-only) · [Laser outputs](#laser-outputs)
([amplitude budget](#amplitude-budget), [output mode](#output-mode)) ·
[External Sync Out (J12)](#external-sync-out-j12) ([self-calibration](#j12-self-calibration)) ·
[Camera line series resistors](#camera-line-series-resistors)
([IDS cameras](#levels-and-pins-of-an-ids-camera), [EVK4 cameras](#evk4-cameras-input-data-and-model)) ·
[Laser interlock](#laser-interlock) · [Status LEDs](#status-leds)

---

## Camera signal chains

Each camera signal passes through two inversions, so it arrives the right way up, with one
dedicated gate per camera.

**Sync (1 MHz)**
`GP15` (clk_gpout1) → U1.2 (74LVC1G04) → `SYNC_N` → U2 ×6 (SN74LVC04AD hex) → `Sync1..6` → R52–R57 (47 Ω) → `Sync1_C..6_C` → J1–J6 pin 5
(U1 and U2 on `+VCAM`; TP3 taps `PWM_1MHz`).

**Trigger**
`GP11` → `PWM_Trig` → U5.2 → `TRIG_N` → U6 ×6 → `Trigger1..6` →
R58–R63 (47 Ω) → `Trigger1_C..6_C` → J1–J6 pin 4. The [External Sync Out](#external-sync-out-j12)
channel to J12 has its own line: `GP9` → `EXT_SYNC_GPIO` → U19.2.

## Why the sync clock is 1 MHz

The sync clock is fixed at **1 MHz** and cannot be changed: the RP2350 clock generator divides the
150 MHz system clock by exactly 150 (300 MHz: by exactly 300). `:SOUR:SYNC:FREQ?` reads it. It does
not depend on the laser timing. The IDS uEye EVS cameras (Prophesee IMX636 sensor) need it at 1 MHz:
a camera that runs as sync slave counts its 1 µs event timestamps on this clock, and Prophesee
requires Sync In to be "a 1MHz pulse train to correspond to the internally generated 1µs timestamp
resolution". Any other frequency makes the timestamps of every camera too long or too short, and an
IMX636 slave sends no data until the clock arrives.

## Trigger source

Rev 3 has no trigger jumper. The firmware sets the source of the camera trigger with
`:OUTP:TRIG:SOUR` ([firmware detail](FIRMWARE_HW.md#camera-trigger-source-and-external-sync-out-j12)):

- **`MARK` (the default):** the cameras are triggered by the marker, which rises with CH1 and
  has its own `MARKERWIDTH`. It repeats at exactly the rate of CH1, so it can never drift away from
  the pulse that it marks.
- **`CH1`:** the cameras are triggered by a copy of the CH1 laser pulse, which the firmware makes
  on GP11: one pulse for each pulse pair, also with `:OUTP:COMB ON`. Prophesee specifies a
  500 ns minimum trigger pulse, so this is only dependable with `WIDTH` ≥ 500 ns.

Both run only while ARMED: with the lasers disarmed the cameras get no trigger. For camera-only
work, open J11 (or put it on 2-3) first, then arm.

**The laser pulse lines carry no trigger load.** `_PULSE_OUT_CH1` goes only to U7 and R17, and
`_PULSE_OUT_CH2` only to U8 and R18. R17 and R18 are each on a branch of 1.80 mm, and the two
lanes have equal lengths ([REROUTE.md](REROUTE.md#laser-lines-and-other-timing-lines)).
So the trigger source cannot change the time between the two laser pulses.

CH1 minus CH2 at U7/U8, simulated (`tools/signal_sim/rev3_sim.py`, typical corner, 4 mA GPIO):
−0.021 / −0.019 ns (rise / fall), and −0.026 to −0.017 ns over the GPIO corners.

**R9 (4.7 k) pulls `PWM_Trig` low and R77 (4.7 k) pulls `EXT_SYNC_GPIO` low,** so all six camera
triggers and J12 idle low before the Pico drives the two pins and with no Pico fitted, instead of
following a floating input. R9, R77, R17 and R18 are 4.7 k because of RP2350 erratum E9 (stepping A2): a pin with its input
buffer on can source approximately 120 µA, and the datasheet gives an external pull-down of
8.2 kΩ or less as a remedy (appendix D.5.1): without it the pin can stay near 2.2 V. Stepping A3
and later do not have this fault. Each resistor loads its GPIO with 0.70 mA while
the pin is high.

Rev 2 selected the source with the jumper J10: see
[HISTORY.md](HISTORY.md#rev-2-board-with-this-firmware).

## Pixel reset (Pico only)

`GP16` → `PIXRST_GATE` → U3.1 and U3.2 (**74LVC1G04** inverter, on `+VCAM`, pins 1 and 2 joined) →
`PIXRST_N` → U4 ×6 (`+VCAM`) → `TDRSTN1..6` → R64–R69 (47 Ω) → `TDRSTN1_C..6_C` → J1–J6 pin 3. R24 (10 k) pulls `PIXRST_GATE` up to +3V3.

**The Pico is the only source.** U3 is a 74LVC1G04 (the part of U1 and U5) on the pattern of a
74LVC1G00 NAND. Pin 1 of the 74LVC1G04 has no internal connection, so U3 inverts `PIXRST_GATE`. (A
74LVC1G00 with both inputs joined does the same and can also be fitted.) After U4 the cameras get TDRSTN = `PIXRST_GATE` (active low at the camera: `0 = pixels in reset`). The gate
idles high (R24 before the firmware runs, then the firmware drives it high while `:PIX:GATE` is `OFF`), so
the cameras run unless the firmware asserts the reset. GP16 drives U3 directly at 3.3 V; U3's inputs
are 5.5 V-tolerant at any supply (VIH 1.17 V at 1.8 V, 2.0 V at 3.3 V). The firmware side is under
[Pixel-reset gate](FIRMWARE_HW.md#pixel-reset-gate-pixgate).

## Laser outputs

```
GP13 → U7.2 → CH1_GATED → U13.2 (INA) → U13.7 (OUTA) → CH1_DRIVE_RAW → R6 68 Ω 2 W → CH1_DRIVE → output mode (J18, R25, R27) → CH1_OUT → J7.1
GP12 → U8.2 → CH2_GATED → U13.4 (INB) → U13.5 (OUTB) → CH2_DRIVE_RAW → R7 68 Ω 2 W → CH2_DRIVE → output mode (J19, R26, R28) → CH2_OUT → J8.1
```

**U7 and U8** are **74AHCT1G08** AND gates on +5 V (the interlock gates; see
[Laser interlock](#laser-interlock)). AHCT has TTL input thresholds (high above 2.0 V), so the
Pico's 3.3 V pulses drive them with ~1.3 V of margin. An LVC gate here would need
0.7 × VCC = 3.5 V to read high, which a 3.3 V GPIO can't guarantee.

**U13** is a TI UCC27524 dual 5 A gate driver, non-inverting, on **VDD = +12V**, with ENA/ENB on
`LASER_PWR_OK` (see [Power-good gate](POWER.md#power-good-gate-u18)). Its inputs are TTL-compatible at any
VDD (high above 1.8–2.3 V, 1 V of hysteresis), so the 5 V AHCT gates drive it directly. Output
pull-up resistance (ROH, the PMOS side that holds a steady load high during a pulse) is **5 Ω typical,
8.5 Ω maximum** for this SOIC-8 (D) package, with no minimum given (TI SLUSFA9; the 2.5 / 5 / 7.5 Ω
often quoted is the DSD package's figure). The budget below takes 0–8.5 Ω; pull-down (ROL) is 0.6 Ω typical, 1.1 Ω maximum (D package), so the low level into 50 Ω is well under the LDP-V's
0.2 V limit.

Its local bypass capacitor **C9 (0.1 µF, 50 V)** sits right beside VDD (pin 6) with its own GND
via, and GND (pin 3) drops straight to the In1 ground plane through a via under the package. That
keeps the supply loop to roughly 1.5–2 nH, so the ~100 mA, few-ns output edges don't bounce VDD into
the top of the pulse. C10 (10 µF) is the bulk reservoir.

U13 adds 17 ns typical, 27 ns maximum of delay (TI SLUSFA9, D package; no minimum is given. The
older die gives 6 / 13 / 23 ns. JLC's listing quotes older-die input thresholds, so the die on the
reel is not known). The delay is the same on both laser channels to within its channel-to-channel
matching (1–2 ns), so the delay between the lasers is preserved. The laser-to-camera timing shifts
by that fixed, calibratable amount.

### Amplitude budget

For 50 Ω mode (J18/J19 on 1-2). The target loads are PicoLas LDP-V 10-70 and LDP-V 240-100
drivers, whose trigger inputs are **50 Ω terminated** and need **4.5–5.2 V high, ≤ 0.2 V low**.
U13's output, R6/R7 and the 50 Ω input form a voltage divider, so the level delivered is
VDD × 50 / (50 + R6 + ROH), where ROH is U13's output resistance:

| Corner | VDD | R6 (68 Ω ±1 %) | ROH | Into 50 Ω |
|---|---|---|---|---|
| Low | 11.54 V (ADJ 588 mV, divider −0.2 %) | 68.68 Ω | 8.5 Ω | **4.54 V** |
| Typical | 11.79 V | 68 Ω | 5 Ω | 4.79 V |
| High | 12.05 V (ADJ 612 mV, divider +0.2 %) | 67.32 Ω | 0 Ω | **5.14 V** |

Every corner passes, with ~0.8 % margin at the low end and ~1.2 % at the high end. Each output
also drives its activity-LED sense divider (14.7 kΩ, 0.8 mA while high), which lowers the level by
1.6 mV (typical) to 2.4 mV (low corner): 4.534 V at the low corner, 0.76 % above 4.5 V
(`tools/signal_sim/results_rev2.md`, case 4). R12 = 100k
(11.8 V) centres the window for this ROH range: The UCC27524 DSD package (ROH 2.5–7.5 Ω) would give
~2.5 % at both ends, but its minimum pulse width (25 ns max) and channel matching (4 ns max) break
the 20 ns WIDTH and the 1–2 ns matching, so the D package stays. Its current die (SLUSFA9) needs an
input pulse of 10 ns typical, 15 ns maximum. The older D-package die needed 15 / 25 ns, and the die
on the reel is not known (see above): check that a 20 ns WIDTH reaches J7/J8 at full height on the
first board ([first-board check 1](../FIRST_BOARD_CHECKS.md#check-1-laser-outputs)); TI only guarantees an output above 1.5 V
into 1.8 nF at the minimum pulse. With the clock switch (300 MHz) the shortest WIDTH, 10 ns, is
below the maximum of either die (15 / 25 ns), so it can be lost or shortened; use WIDTH ≥ 20 ns (≥ 30 ns for an older die) at the outputs. The same
applies to MARKERWIDTH at J12, through U19. The budget assumes a 50 Ω termination at the
driver; a load 1 % high adds ~0.6 %. With 1 % divider
resistors the corners would sit only ~0.7 % inside the window, which is why R12/R13 are 0.1 %.

The budget rests on datasheet corners for U17's reference and U13's output resistance, so a
measurement closes it ([first-board check 1](../FIRST_BOARD_CHECKS.md#check-1-laser-outputs)). The
limits of that check are 0 V to 4.53–5.14 V (typically ~4.79 V) in 50 Ω mode, and in Hi-Z mode, with
the scope at 1 MΩ, 0 V to 4.55–5.08 V with at most ~5 % overshoot (≤ ~5.3 V) at the far end of a 2 m
cable (the source is ~49 Ω).

### Output mode

J18 sets the mode for J7, J19 for J8 and J21 for J12 ([External Sync Out](#external-sync-out-j12),
same circuit with R30/R31/R32). Between R6/R7 and each BNC:

```
CHn_DRIVE ──┬── R25/R26 47 Ω 2 W ──┬── CHn_OUT ── BNC centre pin
            │                      │
        switch pin 1          switch pin 2        switch pin 3 ── CHn_TERM ── R27/R28 82 Ω 2 W ── GND
```

- **Switch at 1-2 (50 Ω mode)** shorts out the 47 Ω, so the output is exactly the circuit budgeted
  above: a ~73 Ω source.
- **Switch at 2-3 (Hi-Z mode)** leaves the 47 Ω in series and adds the 82 Ω resistor to ground. The
  output is then a source of VDD × Rp / (R6 + ROH + Rx + Rp) behind (R6 + ROH + Rx) ∥ Rp, where Rx is
  the 47 Ω and Rp the 82 Ω. Over every corner of VDD, ROH and the 1 % resistors:

  | | Low | Typical | High |
  |---|---|---|---|
  | Open circuit | 4.55 V | 4.79 V | 5.08 V |
  | Into 10 kΩ | 4.53 V | 4.76 V | 5.05 V |
  | Source impedance | 47.4 Ω | 48.7 Ω | 49.8 Ω |
  | Into 50 Ω (wrong mode for an LDP-V) | 2.29 V | 2.43 V | 2.59 V |

  **Why both resistors.** With the source 0.4–5.2 % below the coax's 50 Ω, the first edge reaching an
  unterminated input is 1.00–1.03 × the final level, whatever the cable length. With a scope's
  1 MΩ ∥ 15 pF at the end of the cable, the simulation gives 1.4–4.1 % overshoot (5.28 V peak at the
  high corner) and −0.21 V undershoot, settled within 2 % after 13 ns (1 m) or 33 ns (3 m). That is
  the J12 circuit; J7/J8 are the same circuit. At the 47.4 Ω source corner, not simulated, the
  overshoot could reach ~4.7 %, with the peak still ~5.25 V. A simpler version, just a 51 Ω resistor
  to ground with no series resistor, would be a ~30 Ω source and overshoot by ~25 %, to about 6 V, on any cable longer than the edge.
- **No switch contact:** the 47 Ω in series and no resistor to ground, so ~12 V open circuit and
  3.35–3.66 V into 50 Ω. Set a valid switch position and verify it with a meter.
- **Dissipation in Hi-Z mode** (all 2 W 2512 parts): R27/R28 at most 0.31 W while high; R25/R26 at
  most 0.18 W while high into an open circuit, 0.32 W into 50 Ω, and 0.52 W stuck high into a
  short. The supply current while high is ~60 mA per output, against ~96 mA in 50 Ω mode.
- **Layout.** The 47 Ω resistor sits in line on the BNC centre-pin row, with switch pin 2 on the same
  trace; pin 1 loops back over the resistor to `CHn_DRIVE`, and the 82 Ω resistor and its GND via
  sit beside the switch. In Hi-Z mode that loop is an unterminated stub of ~14 mm, far too short to
  matter at these edge rates. The tracks from the 47 Ω resistors to the BNCs are equal on both
  channels (11.90 mm). The silkscreen reads `LASER n OUT`, with `50Ω` and `HiZ` beside the pin pairs.

> **Match the output mode to the load.** In 50 Ω mode an open-circuit or high-impedance load sees
> ~12 V; use Hi-Z mode for those.
>
> **One driver per output, no BNC tees.** A transmission-line simulation (typical corners, 50 Ω
> mode) gives: J7 and J8 joined into one 50 Ω input → 3.4 V per pulse (the idle channel's 68 Ω sinks
> half), and 6.9 V where the pulses overlap (DELAY < WIDTH), above the LDP-V's 5.2 V damage limit;
> one output teed to two drivers → 3.0 V each. The PiEBV itself survives either (see
> [Board output rating](POWER.md#board-output-rating)).
>
> PicoLas's acceptance test applies: a scope with **50 Ω input termination** must read 0 to
> ~4.9 V. The LDP-V's absolute maximum on its trigger input is 15 V, so an unterminated reflection
> can't exceed it.

## External Sync Out (J12)

```
GP9 → EXT_SYNC_GPIO → U19.2 (INA) → U19.7 (OUTA) → EXT_SYNC_DRIVE_RAW → R30 68 Ω 2 W → EXT_SYNC_DRIVE → output mode (J21, R31, R32) → EXT_SYNC_OUT → J12.1
```

J12 gives other equipment the pulse of the camera trigger: the marker with `:OUTP:TRIG:SOUR MARK`,
a copy of the CH1 laser pulse with `:OUTP:TRIG:SOUR CH1` (see [Trigger source](#trigger-source)).
The firmware drives J12 from GP9 with the same source, width and gating as the camera trigger on
GP11, and with an offset of up to ±8 clock cycles (`:OUTP:EXTS:OFFS`). R77 (4.7 k) holds
`EXT_SYNC_GPIO` low while the Pico does not drive it.

- **Same circuit as a laser output.** U19 is a second UCC27524 on +12V; only channel A is used
  (INB tied to GND, OUTB open). R30 (68 Ω), R31 (47 Ω), R32 (82 Ω) and J21 are the values of R6,
  R25, R27 and J18, so the [amplitude budget](#amplitude-budget) and the
  [output-mode table](#output-mode) apply unchanged: J21 on 1-2 gives 4.53–5.14 V into 50 Ω, J21
  on 2-3 gives 4.55–5.08 V open circuit from a 47–50 Ω source. Ship with J21 on 1-2.
- **Power.** U19's ENA/ENB are on `LASER_PWR_OK` and its VDD on +12V, so J12 is live only with a
  15 V PD charger on J17; on the Pico's USB alone it stays at 0 V. C21 (0.1 µF) sits beside U19 pin 6
  with its own GND via, and C22 (10 µF) is its reservoir, as C9/C10 are for U13.
- **Gated by the arm state, not by the laser interlock.** J12 and the camera triggers pulse only
  while the firmware is ARMED, with both trigger sources, also with J11 open: J11 acts only on the
  laser pulses (U7/U8). The one exception is the [J12 self-calibration](#j12-self-calibration),
  which puts its own pulses on both while DISARMED.
- **Timing: the board measures the offset to the cameras and stores the correction.** J12
  follows GP9 through U19, and the camera trigger lines follow GP11 through U5 and U6, so the two
  are offset by a fixed delay that the datasheets don't pin down. `:OUTP:EXTS:OFFS` moves the GP9
  pulse against the GP11 pulse in whole clock cycles (6.667 ns; 3.333 ns at 300 MHz; range
  ±8 cycles) to correct it, and the firmware keeps the value in flash. `:OUTP:EXTS:CAL?` measures the
  offset with the phase detector U26 and sets this value
  ([J12 self-calibration](#j12-self-calibration)).

  The table gives the simulation of the Rev 3 routes (`tools/signal_sim/rev3_sim.py`,
  `results_rev3.md`; 4 mA default drive, `+VCAM` 1.8 V, J21 on 1-2, J12 into 50 Ω, offset
  setting 0; min / typ / max over the datasheet corners).

  | Path | Rising edge | Falling edge |
  |---|---|---|
  | GP9 → J12 (U19 + R30/J21 + the GP9 edge to U19's threshold) | 9.95 / 21.24 / 32.55 ns | 9.40 / 20.54 / 31.81 ns |
  | GP11 → Trigger1–6 at J1–J6 pin 4 (U5 + U6, mean of the six) | 6.41 / 10.48 / 18.71 ns | 6.81 / 10.74 / 18.98 ns |
  | **J12 minus camera trigger** | **−8.27 / +10.76 / +25.73 ns** | **−8.95 / +9.80 / +24.43 ns** |

  The offset limits are not the difference of the rows above: the two pads share the GPIO corner,
  and the extremes pair a fast U19 with slow U5/U6 or the reverse. The range is wide because U19
  (6–27 ns; TI gives no minimum, 6 ns is the older die's) and U5 + U6 (4–15.5 ns) spread
  independently. The typical value uses U19's 17 ns, which TI specifies at TJ = 125 °C; TI's 25 °C
  curves read 16–16.5 ns rising and 18–19 ns falling, so the typical offset may be about 1 ns less
  on the rising edge and up to 2 ns more on the falling edge. With an older-die U19 (13 ns typical)
  the typical offset is +6.9 ns rising, +5.7 ns falling. With `+VCAM` at 3.3 V (J22) the camera
  edge is about 2.6 ns earlier (typical). Over both camera levels, both dies, both J21 settings
  and both edges the offset is −9.40 to +27.62 ns. The ±8 cycle range covers this: the rest after
  the best setting is at most 3.33 ns at 150 MHz and 1.64 ns at 300 MHz. At 300 MHz the
  +27.62 ns case uses all 8 cycles, with a margin of 0.71 ns to the limit of 8.5 cycles
  (28.33 ns). If both GPIO pads sit at the datasheet VOH/VOL limit, the
  offset can be −10.10 to +30.90 ns, which needs 9 cycles at 300 MHz. On one board the offset is fixed: it holds to about 0.5 ns, plus 1–2 ns over temperature (estimates). It depends on J21: Hi-Z
  mode adds 0.5–0.8 ns. It depends also on the
  camera level (J22). So calibrate with the settings you use. The six trigger lines are length-matched from U6's outputs to the series
  resistors R58–R63 (58.616 mm each, then 6.999 mm from each resistor to its header pin; the
  `TRIG_N` fan-out to U6's inputs is not matched). In the simulation they arrive within
  0.05–0.13 ns of each other at 15 of the 16 corners, and within 0.23 ns at the fast corner
  with `+VCAM` at 3.3 V. Line 6 has the tap of the
  phase detector, which makes it later by 10 to 97 ps.

- **Duty and loads.** J12 is high at most 50 % of the time: the firmware's MARKERWIDTH limit, or
  with `:OUTP:TRIG:SOUR CH1` the pulse-pair rule, also with `:OUTP:COMB ON` (see [Board output rating](POWER.md#board-output-rating)); don't short it. One load per output, no BNC tee,
  as for the laser outputs.
- **Layout.** J21, R31 and R32 copy the Laser 1 block 40 mm lower, on J12's centre-pin row, and
  U19, C21, C22 and R30 copy U13's layout. These parts are in the rigid output block (see the
  laser [Output mode](#output-mode) layout). `LASER_PWR_OK` has 122.1 mm of track, all on F.Cu. The silkscreen reads `EXT SYNC OUT`, with `50Ω` and
  `HiZ` beside J21. The firmware stores the correction of the
  J12 offset ([first-board check 4](../FIRST_BOARD_CHECKS.md#check-4-external-sync-out-j12)).

**In short:** J12 passes a 12 V driver and the camera trigger lines pass the camera buffers, so J12 is
typically about 11 ns later, and from −9 to +28 ns from part to part. Calibrate each board one time if
the instrument must line up with the cameras to better than ~30 ns. The cables are not in the
measurement: RG-58 adds approximately 5.05 ns for each metre.

### J12 self-calibration

```
Trigger6 (U6.12, 5.9 mm) ── R78 750 Ω ── CAL_TRIG ──► U26.1 ┐
                                                            XOR ─ U26.4 ─ CAL_PD ─ R81 10 k ─ CAL_ADC ─► GP26 (ADC0)
EXT_SYNC_DRIVE_RAW (U19.7) ─ R79 10 k ‖ C44 12 pF ─ CAL_DIV ─ R82 47 Ω ─ CAL_SYNC ──► U26.2 ┘       C46 0.1 µF to GND
                                   R80 4.7 k ‖ C45 12 pF to GND
```

U26 is an SN74LVC1G86 on `+VCAM` (C43, 0.1 µF). Its output is high while the two inputs are
different, so the average of the output is in proportion to the time between the edges of the
camera trigger and of J12. R81 and C46 make this average for the Pico ADC. The firmware moves
the J12 pulse from −8 to +8 clock cycles, reads the voltage at each step, and calculates the
offset at which the voltage is lowest (method: [FIRMWARE_HW.md](FIRMWARE_HW.md#self-calibration-of-the-offset)).

- **Divider.** R79/R80 bring the 12 V pulse of U19 to 3.77 V (at +12V = 11.79 V). The inputs
  of U26 accept up to 5.5 V with a supply of 1.8 V or 3.3 V. C44/C45 compensate the divider
  for the input capacitance of U26, so the edge stays fast.
- **R82** is at the divider, at the start of the 45.8 mm track `CAL_SYNC` (21.2 mm F.Cu,
  24.6 mm B.Cu, 2 vias). Without it the track rings at approximately 440 MHz after a fast
  U19 edge, and the gate input crosses its threshold more than one time (simulated: 49 to 60
  of 108 part combinations). With R82 no combination does this.
- **R78** is on the `Trigger6` track, 5.9 mm from U6 pin 12. The track is cut at its pad, so
  the tap adds no length. `CAL_TRIG` is 2.2 mm long.
- **Placement.** The divider and R82 are above U19. U26, R78, C43 and R81 are at U6. C46 is
  below J15 pad 10.

Simulation of the detector (`tools/signal_sim/cal_sim.py`, `results_cal.md`; 490 ngspice runs).
All values are model results, not measurements:

| Item | Result |
|---|---|
| True offset minus measured value, typical, J21 on 1-2 | 3.60 ns (`+VCAM` 1.8 V), 3.31 ns (3.3 V) |
| The same over the part tolerances, J21 on 1-2 | 1.46 to 6.19 ns (1.8 V), 1.04 to 6.32 ns (3.3 V) |
| The same in Hi-Z mode | 0.68 ns more (to 7.03 ns) |
| Board constant in the firmware (`kExtSyncCalBiasFs`) | 3.46 ns |
| Error of the constant | −2.42 / +2.86 ns (J21 on 1-2), −2.42 / +3.58 ns (both modes) |
| Remaining error after the calibration (constant plus half a cycle) | ±6.2 ns at 150 MHz, ±4.5 ns at 300 MHz (J21 on 1-2); ±6.9 / ±5.2 ns over both modes |
| Without calibration | 9.1 ± 18.5 ns |
| Effect of the tap on trigger line 6 | later by 10 to 97 ps (typical 30 ps at 1.8 V, 17 ps at 3.3 V) |
| Effect of the detector load on J12 | later by 0.6 to 43.5 ps |

- The largest part of the tolerance is the input capacitance of U26 pin 1 (0.54 ns for each
  pF through R78). The model uses 6 pF typical (TI SCES222) and 3 to 8 pF as limits; the
  data sheet gives no limits.
- The edge time of the U19 output (1 / 2 / 4 ns) is an estimate.
- **300 MHz:** the measuring range is ±20 ns. With a slow new-die U19 and fast camera
  buffers the measured value is 21.6 ns (1.8 V) or 23.7 ns (3.3 V), and the calibration
  stops with `out of range`. At 150 MHz (±40 ns) all cases are in the range.
- **Voltage at U26 pin 2.** Typical parts: peak 3.84 V at +12V = 11.79 V, 4.93 V at 13.3 V
  with a fast edge. With C44 high and C45 low (5 % each) and a fast edge: 5.27 V at 11.79 V,
  5.94 V for 0.62 ns at 13.3 V. That last case is above the recommended 5.5 V and below the
  absolute maximum of 6.5 V. In the same case the input goes to −1.57 V; R82 limits the
  current in the input clamp to approximately 24 mA (estimate; limit 50 mA). The model has no
  clamp diode.

---

## Camera line series resistors

Each camera line has a 47 Ω resistor (1 %,
0805, LCSC C17714) on the board, between the buffer output and the camera header pin:

| Resistors | Lines | From | To |
|---|---|---|---|
| R52–R57 | `Sync1`–`Sync6` | U2 | J1–J6 pin 5 |
| R58–R63 | `Trigger1`–`Trigger6` | U6 | J1–J6 pin 4 |
| R64–R69 | `TDRSTN1`–`TDRSTN6` | U4 | J1–J6 pin 3 |

The net on the buffer side keeps its name (`Sync1` … `TDRSTN6`). The net on the header side is
`Sync1_C` … `TDRSTN6_C`. The resistor is the source termination of the camera cable. The cable
is a line of about 105 Ω. The buffer output resistance is lower, so an edge with no termination
overshoots at the camera. One value (47 Ω) is used for IDS and EVK4 cameras. Simulation
(`rev2_sim.py`, case 2; `tools/signal_sim/results_rev2.md`), at the camera end of the cable:

| Camera, +VCAM | Series resistor | Steady high level | Peak | After a falling edge | Lowest level after a rising edge |
|---|---|---|---|---|---|
| IDS, 1.8 V | none (Rev 1) | – | 3.02 V | −1.22 V | – |
| IDS, 1.8 V | 47 Ω | – | 2.18 V | −0.34 V | – |
| EVK4, 3.3 V | none | 2.98–3.32 V | 5.58 V | −2.94 V | 2.20 V |
| EVK4, 3.3 V | 47 Ω | 2.83–3.11 V (2.5 V needed) | 3.78 V | −0.88 V | 2.69 V |

With 47 Ω the edge at an IDS camera is at most 0.3 ns later. The EVK4 input current is
3.7–4.6 mA (2.7 mA needed). A wrong J22 setting (3.3 V into an IDS camera) gives 3.20–3.40 V
steady and 4.43 V peak at the 1.8 V pin. The
fast and typical output resistances of the buffers are estimates, not data-sheet values: measure the overshoot
at the camera end ([first-board check 3](../FIRST_BOARD_CHECKS.md#check-3-camera-lines)).

The tables of this section are from the Rev 2 routing. The Rev 3 routing gives the same values to 0.04 V
([Simulation](REROUTE.md#simulation)).

The table above is for one line (`Trigger3`). `rev2_sim.py` also runs all 18 camera lines, each
with its own routed copper, its resistor and its stub to the header pin
(`results_rev2.md`, "All camera lines"). Conditions: fast corner, 2 m cable.

| Camera, +VCAM | Lines | Steady high level | Highest peak | Lowest level after a falling edge | Rise to +VCAM / 2 | Lowest level after a rising edge |
|---|---|---|---|---|---|---|
| IDS, 1.8 V | `Sync1`–`Sync6` | 1.84 V | 2.16 V | −0.33 V | 11.02–11.09 ns | – |
| IDS, 1.8 V | `Trigger1`–`Trigger6` | 1.84 V | 2.17 V | −0.33 V | 10.88–10.91 ns | – |
| IDS, 1.8 V | `TDRSTN1`–`TDRSTN6` | 1.84 V | 2.16 V | −0.32 V | 10.89–10.94 ns | – |
| EVK4, 3.3 V | `Sync1`–`Sync6` | 3.11 V | 3.82 V | −0.92 V | 11.10–11.17 ns | 2.96 V |
| EVK4, 3.3 V | `Trigger1`–`Trigger6` | 3.11 V | 3.77 V | −0.88 V | 10.97–11.00 ns | 2.96 V |

The EVK4 has no pixel-reset input, so `TDRSTN` is run for IDS only. The rise time includes the
board line and the 2 m cable.

### Levels and pins of an IDS camera

The signals are driven by U2/U4/U6 on `+VCAM`, each through its 47 Ω series resistor (R52–R69). Delivered levels: VOH ≥ 1.5 V and VOL ≤ 0.2 V at light load over temperature, against a 1.8 V CMOS input's typical VIH of ~1.17–1.26 V and VIL of ~0.63 V.

Source: IDS UE-39B0XCP-E-GL datasheet, rev 2026-01-09. IDS documents the pins as 1.8 V but publishes no
VIH/VIL, input pull or absolute maximum, so confirm on the bench
([first-board check 3](../FIRST_BOARD_CHECKS.md#check-3-camera-lines)), after check 7 (`+VCAM`):

- With one camera, measure TDRSTN, Trigger and Sync at the camera end of the harness, with a fast probe
  and a short ground. Trigger runs only while ARMED: open J11, so that the lasers stay off, and send
  `:OUTP ON`.
- Compare the overshoot of each edge with what the camera allows. The series resistors are on the
  board, so this is a measurement only: there is no resistor to fit.
- Confirm that the camera does not drive pin 5 (it must be configured as a sync slave).

**Pins 1, 6 and 8 are unconnected on the board** (so are 9 and 10): bare plated holes with no copper to any net, so the board can never short the camera's own supplies (pin 8 is its USB 5 V and pin 1 its 1.8 V output). The only remaining risk is a harness that joins pin 1 or 8 to a ground wire: build it with only wires 2, 3, 4, 5 and 7. Pin 6 is undocumented; don't assume it is a ground.

**Set every camera as a sync *slave*.** The IMX636's SYNC pin is bidirectional (it drives when the sensor is master), and the board drives pin 5 push-pull. A camera left in master mode would fight U2.

### EVK4 cameras: input data and model

With J22 fitted the same headers drive EVK4 cameras at 3.3 V through the
[EVK4 harness](../EVK4_HARNESS.md): pin 5 (Sync) to SYNC_IN_P, pin 4 (Trigger) to TRIG_IN_P, pins 7
and 2 (GND) to SYNC_IN_N and TRIG_IN_N. Pin 3 (TDRSTN) is not used: the EVK4 has no pixel-reset input.
The inputs are opto-coupled (2.5–5.5 V high), which is why they need 3.3 V and not 1.8 V. J22 sets the
level of all six ports, so IDS and EVK4 cameras cannot be used together.

**Why the harness has no resistors.** They are on the board (R52–R63). The output resistance of the
SN74LVC04A is lower than the 105 Ω of the cable. Without a series resistor (+VCAM = 3.3 V) the peak is
5.58 V, above the EVK4 limit of 5.5 V; the lowest level after a rising edge is 2.20 V, below the 2.5 V
high level; and the input current when high is 4.2–5.3 mA (with 47 Ω: 3.7–4.6 mA; 2.7 mA needed).

The EVK4 data of the harness page is from the Prophesee EVK4 HD camera manual, Revision 1.1 (6 January 2023),
section "Electrical Specifications" and section "Synchronization signals". The values and the pin
table of the harness page were compared with the text of that manual:
<https://prophesee.ai/wp-content/uploads/2023/01/EVK4-HD-Prophesee-Evaluation-Kit-Camera-Manual-1.1.pdf>.
The CenturyArks SilkyEvCam HD specification (Rev 1.0.0) shows the same pin assignment:
<https://centuryarks.com/en/wp-content/uploads/2023/08/SilkyEvCam-HD_Spec_Rev100.pdf>.

The manual gives no absolute maximum values and no part number for the optocoupler. The
CenturyArks specification also gives no such value. Thus the −0.91 V undershoot cannot be compared
with a limit (see [Open items](../EVK4_HARNESS.md#open-items)).

The simulation is `tools/signal_sim/rev2_sim.py`, case 2 and case 3
(`tools/signal_sim/results_rev2.md`). The EVK4 input is modelled as a 296 Ω resistor in series with
an LED. This model is an estimate that fits the two currents in the manual.

Open points of the harness design:

- **Plug termination and cable.** Use `IX30G-B-10S-CV(7.0)` with AWG 26–28 cable W1. The EVK4 manual also
  permits `IX31G-B-10S-CV(7.0)` for AWG 24–25; do not use it with W1. The plug and cable sizes are verified in
  [the harness page](../EVK4_HARNESS.md).
- **Input model.** The 296 Ω + LED model is an estimate. On the first harness, measure the level
  between P2.3 and P2.4 with the camera connected: it must be 2.5 V or more when high. If it is
  lower, the remedy is a lower value for R52–R63 on the board. The harness has no part to change.
- **Cable length.** 0.5 m and 2 m were simulated. For a longer cable, do the simulation again
  (`lengths_m` in `tools/signal_sim/devices.json`).

---

## Laser interlock

```
LASER_EN = AND( J11 jumper , EN tap )      -- U10, 74AHCT1G08 on +5 V
J7 output = AND( LASER_EN , CH1 pulse )    -- U7
J8 output = AND( LASER_EN , CH2 pulse )    -- U8
```

| Node | Net | Notes |
|---|---|---|
| J11.1 | `LASER_EN_PU` | R2 3k3 to +5 V |
| J11.2 | `LASER_EN_JMP` | → U10.1, **R8 10k pull-down to GND** |
| J11.3 | `GND` | |
| U10.2 | `LASER_EN_TAP` | R3 3k3 to +5 V (held high: J11 is the only user interlock) |
| U10.4 | `LASER_EN` | → U7.1, U8.1 |

**Fails safe.** R8 holds U10 pin 1 low when J11 has no shunt, so the default is *disabled*. A shunt
on J11 **1-2** enables the hardware interlock (the firmware must also be ARMED; see
[Boot and arming](FIRMWARE_HW.md#boot-and-arming)); **2-3** disables it. With the 1-2 shunt fitted, R2 wins:
5 V × 10/(3.3+10) ≈ **3.76 V**, against U10's **VIH of 2.0 V**, about **1.76 V of margin**. U10's
other input (`LASER_EN_TAP`) is held high by R3.

**E-stop switch: wire it across J11 1-2.** Replace the shunt with a *normally-closed* switch between
J11.1 and J11.2. Closed, it acts like the shunt; pressing it or breaking its cable opens the circuit
and R8 pulls U10.1 low, so the stop fails safe. The silkscreen beside J11 reads `LASER INTERLOCK: ON = 1-2` and
`E-STOP: NC SWITCH ACROSS 1-2`, and the pins are marked **ON** (1-2, lasers enabled) and **OFF**
(2-3).

Without R8 the interlock would be *enabled* with the header empty; R8 makes an empty J11 fail safe.

**Three gates in series.** The firmware's arm state acts before U7/U8 (DISARMED holds their pulse
inputs LOW), the J11/U10 interlock acts at U7/U8, and the power-good gate (`LASER_PWR_OK`, see
[Power-good gate](POWER.md#power-good-gate-u18)) acts on U13's ENA/ENB (and on U19's, for J12). Any one of them alone forces both
BNC centre pins to 0 V, and none can enable a laser that another has disabled. U10 alone carries the
user interlock; U13's enables carry only the power-good gate.

**Pico removed, J17 powered.** J17 can power the board with no module fitted. U7/U8's pulse inputs
would then float, and an enabled interlock would pass whatever they picked up, so **R17/R18
(4.7 kΩ)** hold `_PULSE_OUT_CH1`/`_PULSE_OUT_CH2` low at the socket (J14.17/.16) and the laser
outputs stay at 0 V. With the Pico fitted they cost 0.70 mA per GPIO while high. The camera lines
are not all guarded the same way: R9 holds `PWM_Trig` low and R77 holds `EXT_SYNC_GPIO` low, so the camera triggers and J12 stay
low, but `PWM_1MHz` floats and R24 has no supply (+3V3 comes from the Pico), so Sync and TDRSTN at
the cameras are undefined. That is a nuisance, not a hazard: fit the Pico before connecting cameras.

---

## Status LEDs

Six LEDs on the top side, each with its name on the silkscreen. D2–D6 are in a row 4.8 mm below
the top edge (y = 34.8). D1 stands vertical at (235.5, 35.7).

| LED | Silkscreen | Colour | Lit when | Circuit |
|---|---|---|---|---|
| D2 | `12V OK` | green | the +12V rail is in its window (10.6–13.3 V): the USB-C charger gave 15 V and U17 regulates | +5V → R36 (1 kΩ) → D2 → Q1. Q1 (2N7002) conducts while `LASER_PWR_OK` is high. |
| D3 | `ARMED` | red | the firmware is ARMED **and** J11 is closed **and** the +12V rail is good | `LASER_EN` → R37 (1 kΩ) → D3 → Q2 → Q1. Q2 conducts while GP17 (`ARMED_LED`) is high; R38 (100 kΩ) holds its gate low during a reset and with no Pico fitted. |
| D1 | `3V3` | white | the camera I/O level is 3.3 V (J22 fitted) | `+VCAM` → R33 (100 Ω) → D1. See [+VCAM](POWER.md#vcam-the-camera-signal-supply). |
| D4 | `L1` | red | a pulse leaves the Laser 1 driver (U13, to J7) | U21 (pulse stretcher) on `CH1_DRIVE_RAW` |
| D5 | `L2` | red | a pulse leaves the Laser 2 driver (U13, to J8) | U22 on `CH2_DRIVE_RAW` |
| D6 | `SYNC` | yellow | a pulse leaves the External Sync Out driver (U19, to J12) | U23 on `EXT_SYNC_DRIVE_RAW` |

**D3 `ARMED` shows that all three laser gates are open.** Its current path is in series with the
three conditions: it comes from `LASER_EN` (the output of U10: high only with J11 on 1-2), goes
through Q2 (on only while the firmware drives GP17 high, which it does while ARMED), and returns
through Q1 (on only while `LASER_PWR_OK` is high). So D3 dark with the firmware ARMED means that
J11 is open or the 12 V rail is not good. The LED is an indicator, not a safety device: a failed
LED is dark with the lasers live. `LASER_EN` supplies about 3 mA to D3; U10 (74AHCT1G08, 8 mA
rated) still delivers a valid high level to U7 and U8.

**D4–D6 show real pulses at the driver outputs,** after the firmware gate, the J11 interlock and
the power-good gate. Each LED has a retriggerable monostable (U21–U23, SN74LVC1G123 on +3V3) that
stretches each pulse to about 15 ms (R = 150 kΩ, C = 0.1 µF; nominal, not a timing reference).
One pulse gives one flash; above about 70 pulses a second the LED is on continuously. D6 follows
External Sync Out, which carries the pulse of the camera trigger (the marker, or the CH1 copy
with `:OUTP:TRIG:SOUR CH1`), and is dark without the USB-C charger
because U19 is then disabled.

The trigger input of each monostable is a compensated divider on the 12 V driver output:
10 kΩ with 12 pF (C0G) to the pin, 4.7 kΩ with 22 pF (C0G) to GND (R39/C31/R40/C32 for Laser 1,
R43/C33/R44/C34 for Laser 2, R47/C35/R48/C36 for External Sync Out). The settled level at the pin
is 3.18–3.76 V and the highest peak is 4.14 V
(threshold 2.0 V, input rated to 5.5 V). The capacitors keep the divider ratio for fast
edges near the ratio for DC, so the track to U23 (`SYNC_SENSE`: 36.5 mm on B.Cu and 24.4 mm
on F.Cu) does not slow the edge: a 10 ns pulse holds the pin
above 2.0 V for 8.7 ns or more, and the monostable needs 3 ns (`rev2_sim.py`, case 4). Keep the
ratio C_top / C_bot near R_bot / R_top if you change a value; the input and track add 6–10 pF
to C_bot. The divider takes 0.8 mA from the driver and lowers the output level by 2.4 mV at most
(see [Amplitude budget](#amplitude-budget)).

The dividers are beside R6 (Laser 1), below R7 (Laser 2) and above R30 (External Sync Out). The
sense tracks of Laser 2 and External Sync Out go to U22 and U23 on B.Cu.

**In an enclosure** the LEDs point up from the board. For a view from outside, use a window in
the lid or light pipes above the row.
