# PiEBV hardware reference

This page gives the pins, the connectors, the jumpers and switches, the limits and the ratings of the PiEBV board **Rev 4** (the silkscreen shows `PiEBV Rev 4`). To set up and use the board, start with the [README](README.md) and [Setup](docs/SETUP.md). The reasons, the analysis and the data of other board revisions are in the [design notes](docs/DESIGN_NOTES.md).

Levels and times on this page are design values (data sheets, calculation, simulation). The pulse outputs were not measured on a board: do the [first-board checks](docs/FIRST_BOARD_CHECKS.md#first-board-checks) on each new board.

## Contents

- [At a glance](#at-a-glance) · [How the board works](#how-the-board-works) · [Board views](#board-views)
- [Connectors](#connectors) · [Jumpers and switches](#jumpers-and-switches) · [Status LEDs](#status-leds) · [Test points](#test-points)
- [Pico pins and sockets](#pico-pins-and-sockets) · [Signal chains](#signal-chains)
- [Electrical limits](#electrical-limits) · [Timing limits](#timing-limits) · [Board output rating](#board-output-rating)
- [Laser outputs and output mode](#output-mode) · [External Sync Out (J12)](#external-sync-out-j12) · [Trigger source](#trigger-source)
- [Laser interlock](#laser-interlock) · [Boot and arming](#boot-and-arming) · [Clock switch (J20)](#clock-switch-j20-300-mhz-overclock)
- [Power](#power) · [Mechanical data and enclosure](#mechanical-data-and-enclosure) · [Files](#files)

## At a glance

| Item | Value |
|---|---|
| Board | 160 × 100 mm (EuroCard), 4 copper layers, 1.6 mm FR4 |
| Processor | Raspberry Pi Pico 2 W, in sockets (not soldered) |
| Power input | J17, USB-C PD, **15 V** (a charger rated 30 W or more) |
| Power from the Pico's USB only | the logic and the cameras run; the laser outputs, J12 and the fan are off |
| Laser outputs | J7, J8: BNC, 4.53–5.14 V into 50 Ω, or 4.55–5.08 V into high impedance (switch) |
| External Sync Out | J12: BNC, the pulse of the camera trigger, same levels |
| Camera ports | J1–J6: pixel reset, trigger and 1 MHz sync at 1.8 V, or at 3.3 V with J22 fitted |
| Time step | 6.667 ns (150 MHz clock), or 3.333 ns with the clock switch J20 (300 MHz overclock) |
| Hardware stops of the lasers | J11 (interlock, E-stop) and unplugging J17 |
| Fan supply | J23: 12 V, 200 mA maximum |

## How the board works

```
 USB-C charger ──► J17 ──► power section ──┬─► +5 V  (logic, Pico) ◄── also from the Pico's USB
   (15 V)                                   ├─► +VCAM (camera signals): 1.8 V, or 3.3 V with J22 fitted
                                            ├─► +12 V (output drivers), checked by a voltage window (U18)
                                            │   (+3.3 V comes from the Pico itself)
                                            └─► +12V_FAN (cooling fan header J23), from its own regulator (U24)

 PC ──USB──► Pico 2 W ──┬─ CH1, CH2 ──► interlock ──► 12 V driver ──► output resistors ──► J7, J8
                        │             (arm, J11)      (U13, on only    and mode switches      Laser 1, 2
                        │                              if 12 V is OK)  (R6/R7, J18/J19)
                        ├─ camera trigger ───────────► +VCAM buffers ──► camera trigger (J1–J6)
                        ├─ external sync ────────────► 12 V driver (U19) ──► R30, J21 ──► J12
                        │                                                    External Sync Out
                        ├─ 1 MHz sync ───────────────► +VCAM buffers ──► camera sync    (J1–J6)
                        └─ pixel gate ───────────────► +VCAM buffers ──► camera pixel reset
```

- **The Pico makes all the timing** from one clock.
- **A laser pulse passes three gates in series:** the arm state of the firmware, the interlock J11 and the 12 V power-good gate (U18).
- **Each camera line** has its own buffer gate and its own 47 Ω series resistor on the board.
- **The Pico is the only source** of the camera pixel reset.

Names on this page: `U13.7` is pin 7 of part U13. Names in `code` are net names of the schematic. "Shunt" is the plastic jumper cap; a switch position is set by its actuator. "Hi-Z" is high impedance.

## Board views

**Top view**

![Top view](docs/img/render_top.png)

**Top side: part names, pads and part outlines.** 75 parts have no name on the board itself (for example D1–D7, U20–U23 and R33–R70). Use this image to find them.

![Top silkscreen and pads](docs/img/top_assembly.png)

There are no parts on the bottom side. The images of the copper layers are in the [design notes](docs/design/LAYOUT.md#board-images).

## Connectors

Positions are as seen from the top side, with the BNCs on the right.

| Ref | Function | Type | Position |
|---|---|---|---|
| [J1–J6](#j1j6-cameras) | Camera ports 1–6 | 2×5 IDC header, 2.54 mm | bottom edge, J1 at the left |
| [J7](#bncs-50-ω) | Laser 1 output | BNC, 50 Ω | right edge, top |
| [J8](#bncs-50-ω) | Laser 2 output | BNC, 50 Ω | right edge, middle |
| [J12](#bncs-50-ω) | External Sync Out | BNC, 50 Ω | right edge, below J8 |
| [J17](#j17-usb-c-power-input) | Power input, 15 V | USB-C, power only | right edge, below J12 |
| Pico micro-USB | Commands, control page, firmware | on the Pico | left edge, top |
| [J23](#j23-fan) | Fan supply, 12 V | 1×2 header, 2.54 mm | bottom right, between J6 and U24 |
| J11 | Interlock, E-stop | 1×3 header, 2.54 mm | centre ([Jumpers and switches](#jumpers-and-switches)) |
| J14, J15 | Sockets of the Pico | 1×20 sockets | top left ([Pico pins](#pico-pins-and-sockets)) |
| TP3 | 1 MHz clock and GND, for a scope | 1×2 right-angle header | left edge, below the Pico ([Test points](#test-points)) |

### J1–J6: cameras

Pins 1–8 agree 1:1 with the 8-pin I/O connector of the **IDS uEye UE-39B0XCP-E** (IDS part 1011378). Pin 1 is the top-left pin (square pad).

| Pin | Board | IDS camera (data sheet UE-39B0XCP-E-GL, rev 2026-01-09) |
|---|---|---|
| 1 | not connected | Voltage output 1.8 V, max. 50 mA |
| 2 | GND | Ground (GND) |
| 3 | `TDRSTNn`: pixel reset, active low | TDRSTN (sensor), 1.8 V |
| 4 | `Triggern` | Trigger input (sensor), 1.8 V |
| 5 | `Syncn`: 1 MHz | SYNC (sensor), 1.8 V |
| 6 | not connected | – |
| 7 | GND | Ground (GND) |
| 8 | not connected | USB Power: 5 V, max. 400 mA |
| 9, 10 | not connected | (no counterpart) |

| Level at pins 3, 4, 5 | J22 open | J22 fitted |
|---|---|---|
| Signal level | 1.8 V | 3.3 V |
| Cameras | IDS | Prophesee EVK4, with the [EVK4 harness](docs/EVK4_HARNESS.md) |
| Output levels | VOH ≥ 1.5 V, VOL ≤ 0.2 V at light load | 2.83–3.11 V at the EVK4 input (simulation) |

> **3.3 V destroys the 1.8 V pins of an IDS camera.** J22 sets the level of all six ports together. Do not fit J22 with an IDS camera connected, and do not use IDS and EVK4 cameras together.
>
> **In the harness, use only wires 2, 3, 4, 5 and 7.** The board does not connect pins 1, 6, 8, 9 and 10. Never join pin 1 or pin 8 to a ground wire: pin 1 is the camera's 1.8 V output and pin 8 is its USB 5 V. Pin 6 has no documented function: do not use it as a ground.
>
> **Set every camera as a sync *slave*.** The board drives pin 5. A camera in master mode drives the same line.

- IDS does not publish the input thresholds of the camera. Measure the levels with one camera first ([first-board check 3](docs/FIRST_BOARD_CHECKS.md#check-3-camera-lines)).
- The series resistors are on the board: R52–R57 (Sync), R58–R63 (Trigger), R64–R69 (TDRSTN), 47 Ω each. Do not add resistors to a harness.
- The EVK4 has no pixel-reset input: pin 3 is not used with it.
- Fit the Pico before you connect cameras. Without the Pico, Sync and TDRSTN are undefined.

### BNCs (50 Ω)

| Ref | Label | Signal | Mode switch |
|---|---|---|---|
| J7 | `LASER 1 OUT` | Laser 1 (CH1) | J18 |
| J8 | `LASER 2 OUT` | Laser 2 (CH2) | J19 |
| J12 | `EXT SYNC OUT` | the pulse of the camera trigger | J21 |

- Shells are on GND. The levels are under [Output mode](#output-mode).
- Part: Kinghelm **KH-BNC50-3511** (50 Ω, right angle; LCSC C2837587). **Never fit the 75 Ω KH-BNC75-3511.**
- The housing is plastic. In an enclosure, use the panel nuts and shim washers ([Mechanical data](#mechanical-data-and-enclosure)).

### J17: USB-C power input

- HRO TYPE-C-31-M-17, 6 pins, **power only**: VBUS, CC1, CC2 and GND. It has no data contacts. Label: `POWER ONLY` / `USB-C PD 15 V`.
- Use a USB-PD charger that offers 15 V. Any charger rated above 27 W must offer it (in practice, 30 W or more).
- Commands and firmware go through the Pico's own micro-USB port.

### J23: fan

| Pin | Net | Mark |
|---|---|---|
| 1 (bottom pin) | `+12V_FAN` | `+` |
| 2 | GND | `-` |

- For one 2-wire 12 V DC fan of 40 mm, **200 mA maximum**. Label: `J23  FAN 12V`, `0.2 A MAX`.
- **Do not fit a shunt on J23.** It shorts the fan supply to GND. J23 is a fan header; J20 is a DIP switch and J22 is a 2-pin header.
- J23 has no key: connect the fan with the correct polarity.
- Do not connect a fan to the +12V rail of the output drivers.
- The fan runs at all times while J17 gets 15 V. There is no firmware control and no tachometer input.
- There is no fuse. The regulator U24 has a current limit (short circuit: 240 mA typical, peak 700 mA typical) and thermal protection (data-sheet values, not tested on this board).

## Jumpers and switches

Pin 1 has the square pad. The board labels and the full description are in [Setup](docs/SETUP.md#jumpers-and-switches).

| Ref | Function | Position 1-2 | Position 2-3 | Open / other | Normal |
|---|---|---|---|---|---|
| **J11** | Laser interlock | shunt: lasers enabled (the firmware must also be ARMED) | shunt: lasers off | lasers off | 1-2, or an E-stop switch |
| **J18** | Output mode of J7 (Laser 1) | switch: 50 Ω mode | switch: Hi-Z mode | **not permitted; verify with a meter** | 1-2 |
| **J19** | Output mode of J8 (Laser 2) | switch: 50 Ω mode | switch: Hi-Z mode | **not permitted; verify with a meter** | 1-2 |
| **J21** | Output mode of J12 | switch: 50 Ω mode | switch: Hi-Z mode | **not permitted; verify with a meter** | 1-2 |
| **J20** (2 pins) | [Clock switch](#clock-switch-j20-300-mhz-overclock), read at start-up | DIP ON: 300 MHz overclock | – | DIP OFF: 150 MHz | OFF |
| **J22** (2 pins) | Camera signal level, all six ports | shunt: 3.3 V (EVK4) | – | open: 1.8 V (IDS) | open |

On Rev 4, J18, J19 and J21 are SPDT slide switches. Verify which actuator position closes 1-2 and
which closes 2-3 with a meter before power. J20 is an SPST DIP switch; OFF is the rated clock.

The camera trigger source is a command, not a hardware setting ([Trigger source](#trigger-source)).

| Ref | Pin 1 | Pin 2 | Pin 3 | Position of pin 1 |
|---|---|---|---|---|
| J11 | `LASER_EN_PU` (R2 3.3 kΩ to +5V) | `LASER_EN_JMP` (U10.1; R8 10 kΩ to GND) | GND | left |
| J18 | `CH1_DRIVE` | `CH1_OUT` (J7) | `CH1_TERM` (R27) | top |
| J19 | `CH2_DRIVE` | `CH2_OUT` (J8) | `CH2_TERM` (R28) | top |
| J21 | `EXT_SYNC_DRIVE` | `EXT_SYNC_OUT` (J12) | `EXT_SYNC_TERM` (R32) | top |
| J20 | `CLK_SEL_JMP` (R29 1 kΩ to GP10) | GND | – | bottom |
| J22 | GND | R35 1 kΩ to `VCAM_SEL` (U20.4) | – | top |

**Before you change J22 or connect an IDS camera:**

1. Switch the power off to change J22.
2. Look at D1 (`3V3`, white): lit = 3.3 V, dark = 1.8 V.
3. Measure `+VCAM` at TP8 with a meter. It must be 1.8 V with J22 open. If it is not, do not connect an IDS camera ([first-board check 7](docs/FIRST_BOARD_CHECKS.md#check-7-camera-signal-level)).

## Status LEDs

The LEDs are on the top side. D2–D6 are in a row near the top edge. D1 is next to J22.

| LED | Label | Colour | Lit when | Driven by |
|---|---|---|---|---|
| D2 | `12V OK` | green | the +12V rail is in its window (10.6–13.3 V) | `LASER_PWR_OK`, Q1 |
| D3 | `ARMED` | red | the firmware is ARMED **and** J11 is closed **and** +12V is good | `LASER_EN`, GP17 (Q2), Q1 |
| D1 | `3V3` | white | the camera signal level is 3.3 V (J22 fitted) | `+VCAM` |
| D4 | `L1` | red | a pulse leaves the Laser 1 driver | U21 on `CH1_DRIVE_RAW` |
| D5 | `L2` | red | a pulse leaves the Laser 2 driver | U22 on `CH2_DRIVE_RAW` |
| D6 | `SYNC` | yellow | a pulse leaves the driver of J12 | U23 on `EXT_SYNC_DRIVE_RAW` |

- **An LED is an indicator, not a safety device:** a failed LED is dark with the lasers live.
- D3 dark with the firmware ARMED means that J11 is open or the 12 V rail is not good.
- D4–D6 show each pulse for about 15 ms. Above about 70 pulses a second they are on continuously. They are dark without the 15 V charger.

## Test points

TP4–TP9 are bare 1.5 mm pads on the top side, marked with the rail name.

| Ref | Mark | Signal | Expected | Position (KiCad x, y in mm) |
|---|---|---|---|---|
| TP3.1 | `1MHz Clock` | `PWM_1MHz`, from the Pico (3.3 V) | 1 MHz, 50 % duty | left edge |
| TP3.2 | `GND` | GND | – | left edge |
| TP4 | `12V` | +12V | 11.8 V (11.54–12.05 V) | 237.0, 50.0 |
| TP5 | `5V` | +5V | ~5.0 V from J17, ~4.7 V from the Pico's USB alone | 201.0, 45.0 |
| TP6 | `3V3` | +3V3 | 3.3 V | 220.9, 36.6 |
| TP7 | `1V8` | +1V8 | 1.8 V (±2 %) | 225.0, 43.75 |
| TP8 | `VCAM` | +VCAM | 1.8 V (J22 open), 3.3 V (J22 fitted) | 230.5, 50.3 |
| TP9 | `GND` | GND, the reference for the meter | – | 240.6, 48.6 |

- **TP3 is a monitor point. Do not drive it:** the Pico drives the same line.
- The laser pulses have no monitor header. Measure at J7 and J8, or at the Pico side: R17 pin 1 (Laser 1, `_PULSE_OUT_CH1`) and R18 pin 1 (Laser 2, `_PULSE_OUT_CH2`).
- `VBUS_PD` has no test pad. Measure it at C12.

## Pico pins and sockets

The Pico 2 W goes into two 1×20 sockets, 17.78 mm apart: **J15** (top row) and **J14** (bottom row). Components are up and the USB end is at the left board edge. Pad 1 of both sockets is at the left. **The two rows do not number in the same direction:**

```
J14 pad n  =  Pico pin n          (pads 1..20 -> pins 1..20)
J15 pad m  =  Pico pin (41 - m)   (pads 1..20 -> pins 40..21)
```

> **A Pico that is fitted the other way round can be destroyed:** the +5 V of the board then goes to one of its signal pins. Pico pin 1 goes into J14 pad 1, at the pin-1 mark.

### Signal pins

The constants are in `src/board.h`.

| GPIO | Pico pin | Socket pad | Net | Direction and function | Idle level without firmware | Constant |
|---|---|---|---|---|---|---|
| GP9 | 12 | J14.12 | `EXT_SYNC_GPIO` | out: External Sync Out (U19 → J12) | low, R77 4.7 kΩ | `kPinExtSync` |
| GP10 | 14 | J14.14 | `CLK_SEL` | in: clock switch (R29 1 kΩ → J20.1), read at start-up | high, internal pull-up | `kPinClockSel` |
| GP11 | 15 | J14.15 | `PWM_Trig` | out: camera trigger (U5 → U6 → Trigger1–6) | low, R9 4.7 kΩ | `kPinTrigger` |
| GP12 | 16 | J14.16 | `_PULSE_OUT_CH2` | out: Laser 2 (U8 → U13 → J8) | low, R18 4.7 kΩ | `kPinCh2` |
| GP13 | 17 | J14.17 | `_PULSE_OUT_CH1` | out: Laser 1 (U7 → U13 → J7) | low, R17 4.7 kΩ | `kPinCh1` |
| GP15 | 20 | J14.20 | `PWM_1MHz` | out: 1 MHz sync (U1 → U2 → Sync1–6, TP3) | not defined | `kPinSync` |
| GP16 | 21 | J15.20 | `PIXRST_GATE` | out: pixel reset, active low (U3 → U4 → TDRSTN1–6) | high (no reset), R24 10 kΩ to +3V3 | `kPinPixGate` |
| GP17 | 22 | J15.19 | `ARMED_LED` | out: `ARMED` LED (Q2 → D3), status only | low, R38 100 kΩ | `kPinArmedLed` |
| GP26 (ADC0) | 31 | J15.10 | `CAL_ADC` | analog in: phase detector of the [J12 self-calibration](#j12-self-calibration) | – | `kPinCalAdc` |

CH1 is the higher GPIO (GP13) and CH2 is the lower one (GP12).

### Power pins

| Pico signal | Pico pin | Socket pad | Net |
|---|---|---|---|
| GND | 3, 8, 13, 18 | J14.3, .8, .13, .18 | GND |
| GND (33 = AGND) | 38, 33, 28, 23 | J15.3, .8, .13, .18 | GND |
| 3V3_OUT | 36 | J15.5 | +3V3 |
| VSYS | 39 | J15.2 | +5V |
| VBUS | 40 | J15.1 | **not connected** |

- All other socket pads are not connected. There is no GPIO breakout header.
- **Do not connect Pico VBUS to VSYS.** J17 also feeds VSYS and would push current back into the USB host.

## Signal chains

U1–U6 run on `+VCAM`. U7, U8 and U10 (74AHCT1G08) run on +5V. U13 and U19 (UCC27524) run on +12V, and `LASER_PWR_OK` enables them.

```
Sync     GP15 → U1.2 (74LVC1G04) → SYNC_N → U2 ×6 (SN74LVC04AD) → Sync1..6 → R52–R57 (47 Ω) → Sync1_C..6_C → J1–J6 pin 5
Trigger  GP11 → PWM_Trig → U5.2 (74LVC1G04) → TRIG_N → U6 ×6 → Trigger1..6 → R58–R63 (47 Ω) → Trigger1_C..6_C → J1–J6 pin 4
Reset    GP16 → PIXRST_GATE → U3.1 and U3.2 (74LVC1G04) → PIXRST_N → U4 ×6 → TDRSTN1..6 → R64–R69 (47 Ω) → TDRSTN1_C..6_C → J1–J6 pin 3
Laser 1  GP13 → U7.2 → CH1_GATED → U13.2 (INA) → U13.7 (OUTA) → CH1_DRIVE_RAW → R6 68 Ω 2 W → CH1_DRIVE → J18, R25, R27 → CH1_OUT → J7.1
Laser 2  GP12 → U8.2 → CH2_GATED → U13.4 (INB) → U13.5 (OUTB) → CH2_DRIVE_RAW → R7 68 Ω 2 W → CH2_DRIVE → J19, R26, R28 → CH2_OUT → J8.1
Ext sync GP9 → EXT_SYNC_GPIO → U19.2 (INA) → U19.7 (OUTA) → EXT_SYNC_DRIVE_RAW → R30 68 Ω 2 W → EXT_SYNC_DRIVE → J21, R31, R32 → EXT_SYNC_OUT → J12.1
```

- No chain inverts the signal: a HIGH Pico pin gives a HIGH output.
- TDRSTN is active low: `0` = pixels in reset.
- U13 adds a fixed delay of 17 ns typical, 27 ns maximum to both laser pulses, equal to within 1–2 ns. The time between the two lasers does not change. The time from the lasers to the cameras shifts by this fixed amount.

## Electrical limits

| Where | Limit |
|---|---|
| J1–J6 pins 3, 4, 5 with an IDS camera | 1.8 V only. **3.3 V destroys the camera pins.** Keep J22 open. |
| J7, J8, J12 | One load for each output. **No BNC tee, and do not join outputs.** Do not short J12. |
| PicoLas LDP-V 10-70 and LDP-V 240-100, trigger input | 50 Ω terminated, 4.5–5.2 V high, ≤ 0.2 V low. Absolute maximum 15 V. |
| J17 | USB-PD, 15 V. |
| VBUS_PD at U14 (VHV, VBUS, CC1, CC2) | rated to 32 V |
| +12V (output drivers) | 10.6–13.3 V, or U18 switches U13 and U19 off (undervoltage 10.6 V rising / 10.4 V falling, overvoltage 13.3 V) |
| +12V current | current limit of U17: 400 mA ±10 % (360 mA minimum) |
| J23 (fan) | 200 mA maximum |
| +3V3 (Pico 3V3_OUT) | Raspberry Pi recommends a load below 300 mA |
| +VCAM | at most 58 mA for six EVK4 cameras (calculated) |
| +5V from the Pico's USB alone | ~4.7 V typical. The 74AHCT gates are specified from 4.5 V: a host whose USB is below ~4.8 V puts them just outside their rated range. |
| TP3.1 | an output. The input that it goes to (U1) has VIH ≥ 1.17 V and VIL ≤ 0.63 V at +VCAM = 1.8 V (2.0 V and 0.8 V at 3.3 V), and is 5.5 V-tolerant. |

**No laser-driver ratings are in the firmware.** The permitted pulse width, duty and spacing depend on your laser driver: set values within its ratings.

## Timing limits

The firmware checks all settings together on every command, after it rounds them to whole clock cycles. Each query returns the realized value. The commands are in the [command reference](docs/COMMANDS.md#timing).

| Clock | One cycle | 3 cycles | 8 cycles | 13 cycles |
|---|---|---|---|---|
| 150 MHz (J20 OFF) | 6.667 ns | 20.000 ns | 53.333 ns | 86.667 ns |
| 300 MHz (J20 ON) | 3.333 ns | 10.000 ns | 26.667 ns | 43.333 ns |

**Limits that the firmware applies**

| Setting | Limit |
|---|---|
| WIDTH, MARKERWIDTH | ≥ 3 cycles. A shorter value is rejected, not rounded up (at 150 MHz: 16 ns or less). |
| DELAY | ≤ 1/FREQ − 2 × WIDTH. (WIDTH is thus at most half the period.) |
| DELAY, short pulses | ≤ 1/FREQ − WIDTH − 13 cycles (applies only to WIDTH below 13 cycles) |
| DELAY with `:OUTP:COMB ON` | ≥ WIDTH + 1 cycle |
| MARKERWIDTH | ≤ half the period (**50 % duty**: this protects R30 if J12 is shorted) |
| MARKERWIDTH, short periods | ≤ 1/FREQ − 13 cycles − a positive EXTSYNCOFFSET |
| WIDTH with `:OUTP:TRIG:SOUR CH1` | ≤ 1/FREQ − 13 cycles − a positive EXTSYNCOFFSET. MARKERWIDTH is not checked. |
| EXTSYNCOFFSET (`:OUTP:EXTS:OFFS`) | ±8 cycles. Refused while ARMED. |
| PIXLEAD | ≥ 13 cycles |
| PIXLEAD + DELAY + WIDTH + PIXLAG | ≤ 1/FREQ − 3 cycles |
| `:OUTP:COMB` | can change only while DISARMED |
| SYNC | fixed at 1 MHz |

**Limits that the firmware does not check**

| Limit | Reason |
|---|---|
| **WIDTH ≥ 20 ns at J7 and J8, MARKERWIDTH ≥ 20 ns at J12** (≥ 30 ns if the driver has the older die) | The minimum input pulse of the drivers U13 and U19 can be as long as 15 ns (older die: 25 ns). The die of the fitted part is not known. **At 300 MHz the firmware accepts 10 ns, and such a pulse can be lost or shortened.** |
| **WIDTH ≥ 500 ns with `:OUTP:TRIG:SOUR CH1`**, MARKERWIDTH ≥ 500 ns, with Prophesee cameras | the minimum trigger pulse that Prophesee specifies |
| The ratings of your laser driver | `:OUTP:COMB ON` sends both pulses of each pair to **both** outputs: each driver gets two pulses per period |

**Pixel reset (`:PIX:GATE`).** `OFF`: the pixels are never held in reset. `ARMed`: the gate runs only while the laser pins carry pulses. `ALWays`: always. The first pulse pair after a start has no reset before it. DISARM, a restart hold-off and a reset leave the pixels free.

## Board output rating

**No firmware setting can overload the laser outputs.** They carry any duty that the firmware accepts (up to 50 % per output, 67 % with `:OUTP:COMB ON`). R6/R7, R30, R25–R28, R31 and R32 are 2 W parts.

| Situation (50 Ω mode, unless the row says Hi-Z) | Current | Dissipation |
|---|---|---|
| Output high into 50 Ω | ~96 mA per output (at most 103 mA), ~200 mA for both, at most ~310 mA for all three | at most 0.71 W in R6/R7 (R30 for J12) while high |
| Output into a shorted BNC, at the highest duty the firmware allows | at most 358 mA while high with both laser outputs shorted | at most 1.45 W (J12: at most 1.08 W in R30) |
| Output **stuck** high into a short (a fault: the firmware never holds an output high) | | 1.5–2.16 W in R6/R7 or R30: at the 2 W rating, and up to 8 % over it in the worst case |
| Hi-Z mode, while high | ~60 mA per output into an open circuit, ~100 mA into a short | R27/R28 (R32) at most 0.31 W; R25/R26 (R31) at most 0.18 W open, 0.32 W into 50 Ω, 0.52 W stuck high into a short |

- **Don't short J12.** It is high for up to 50 % of the time.
- Shorts on several outputs at once can exceed the limit of U17. The +12V rail then falls and `LASER_PWR_OK` switches all three outputs off. This can repeat while the short lasts.

## Output mode

J18 sets the mode of J7 (Laser 1), J19 of J8 (Laser 2) and J21 of J12 (External Sync Out). The three circuits are the same (J12: R30, R31, R32).

```
CHn_DRIVE ──┬── R25/R26 47 Ω 2 W ──┬── CHn_OUT ── BNC centre pin
            │                      │
        switch pin 1          switch pin 2        switch pin 3 ── CHn_TERM ── R27/R28 82 Ω 2 W ── GND
```

| Switch position | Use it for | Source impedance | Level: low corner / typical / high corner |
|---|---|---|---|
| **1-2**, 50 Ω mode | a 50 Ω terminated load (LDP-V) | ~73 Ω | into 50 Ω: 4.54 / 4.79 / 5.14 V. **Into an open circuit or a high-impedance load: ~12 V.** |
| **2-3**, Hi-Z mode | a load with no termination | 47.4 / 48.7 / 49.8 Ω | open circuit: 4.55 / 4.79 / 5.08 V; into 10 kΩ: 4.53 / 4.76 / 5.05 V; into 50 Ω (wrong mode for an LDP-V): 2.29 / 2.43 / 2.59 V |
| none / between positions | **not permitted. Set a valid switch position.** | – | open circuit ~12 V; into 50 Ω 3.35–3.66 V |

With the load of the activity LED, the low corner of the 50 Ω mode is 4.53 V.

> **Match the output mode to the load.** In 50 Ω mode an open-circuit or high-impedance load gets ~12 V. Use Hi-Z mode for such a load.
>
> **One driver per output, no BNC tees.** J7 and J8 joined into one 50 Ω input give 3.4 V per pulse, and 6.9 V where the pulses overlap (DELAY < WIDTH). That is above the LDP-V's 5.2 V damage limit. One output on two drivers gives 3.0 V each. To send both pulses to one laser, or to both lasers, use `:OUTP:COMB ON`.

- Check before you connect a laser driver: a scope with **50 Ω input termination** must show 0 to ~4.9 V ([first-board check 1](docs/FIRST_BOARD_CHECKS.md#check-1-laser-outputs)).
- Hi-Z mode into a scope input (1 MΩ ∥ 15 pF) at the end of a cable: 1.4–4.1 % overshoot, 5.28 V peak at the high corner (simulation).

## Trigger source

The command `:OUTP:TRIG:SOUR` sets what the camera trigger lines and J12 carry ([command reference](docs/COMMANDS.md#camera-trigger-and-external-sync-out)).

| Setting | Camera trigger and J12 |
|---|---|
| **`MARK`** (set at each start and by `*RST`) | the marker: it rises with CH1 and is MARKERWIDTH wide |
| **`CH1`** | a copy of the CH1 laser pulse: the same rise, WIDTH wide, one for each pulse pair (also with `:OUTP:COMB ON`) |

**Both run only while ARMED.** While DISARMED the camera trigger and J12 are LOW. To run the cameras without the lasers, open J11 (or put it on 2-3) **first**, then send `:OUTP ON`. The 1 MHz sync always runs.

## External Sync Out (J12)

J12 gives other equipment the pulse of the camera trigger: the same source, the same width, and it runs at the same times.

| Property | Value |
|---|---|
| Level, J21 on 1-2 | 4.53–5.14 V into 50 Ω |
| Level, J21 on 2-3 | 4.55–5.08 V into an open circuit, from a 47–50 Ω source |
| Supply | needs the 15 V charger on J17. On the Pico's USB alone, J12 stays at 0 V. |
| Duty | at most 50 % |
| J12 against the camera trigger, not calibrated | typically ~11 ns later; −9.4 to +27.6 ns over all part tolerances (simulation) |
| The same after the self-calibration | ±6.2 ns at 150 MHz, ±4.5 ns at 300 MHz with J21 on 1-2; ±6.9 ns and ±5.2 ns over both modes (simulation) |

- **J11 does not stop J12 or the camera triggers.** With J11 open and the firmware ARMED they pulse, and the lasers stay off.
- `:OUTP:EXTS:OFFS` moves the J12 pulse against the camera trigger in whole clock cycles. The firmware keeps the value in flash, and `*RST` does not change it.
- One load, no BNC tee, no short.

### J12 self-calibration

`:OUTP:EXTS:CAL?` measures the offset between J12 and the camera trigger with a phase detector on the board (U26, GP26) and sets the correction. The procedure is in [Setup](docs/SETUP.md#calibrate-j12) and the reply and the errors are in the [command reference](docs/COMMANDS.md#external-sync-out-calibration).

- The board must be DISARMED and the 15 V charger must be connected.
- **The cameras and J12 get pulses for approximately 0.2 s, although the board is DISARMED.** This is the only such case. The laser outputs stay off.
- Calibrate at 150 MHz: the measuring range is ±40 ns. At 300 MHz it is ±20 ns, the command can give `out of range`, and the result is not stored.
- Calibrate again after a change of J21 or J22.
- The accuracy was not measured on a board.

## Laser interlock

```
LASER_EN = AND( J11 pin 2 , LASER_EN_TAP )   -- U10; LASER_EN_TAP is held high by R3 (3.3 kΩ to +5V)
J7 output = AND( LASER_EN , CH1 pulse )      -- U7
J8 output = AND( LASER_EN , CH2 pulse )      -- U8
```

| J11 | Laser outputs |
|---|---|
| shunt on **1-2** (`ON`) | enabled (the firmware must also be ARMED, and +12V must be good) |
| shunt on **2-3** (`OFF`) | disabled |
| no shunt | disabled (fails safe: R8 pulls the line low) |

- **E-stop switch: wire it across J11 1-2.** Remove the shunt and connect a *normally-closed* switch between J11.1 and J11.2. If you press it, or if its cable breaks, the lasers go off.
- **Three gates in series.** Each one alone holds J7 and J8 at 0 V, and none can enable a laser that another has disabled:

  | Gate | Acts on | Also stops J12 | Also stops the camera trigger |
  |---|---|---|---|
  | Firmware arm state | pulse inputs of U7/U8 | yes | yes |
  | J11 (U10) | U7/U8 | **no** | **no** |
  | 12 V power-good (`LASER_PWR_OK`, U18) | enable pins of U13 and U19 | yes | **no** |

- With the Pico removed and J17 powered, the laser outputs, the camera triggers and J12 stay at 0 V (R17/R18, R9, R77).

## Boot and arming

| State | Laser outputs J7, J8 | Camera trigger and J12 | 1 MHz sync |
|---|---|---|---|
| Reset, start-up | LOW | LOW | starts during the start-up |
| DISARMED (after every start) | LOW | LOW | runs |
| DISARMED, during `:OUTP:EXTS:CAL?` | LOW | measurement pulses for approximately 0.2 s | runs |
| ARMED | pulses, within one pulse period (≤ 1 s) | pulses, started together with the laser pins | runs |

- **The firmware starts DISARMED.** It stays so until a host sends `:OUTP ON`: over the USB serial port, from the control page of the board, or over the network. There is no password on the network.
- **J7 and J8 pulse only when all three are true:** the firmware is ARMED, J11 is on 1-2, and `LASER_PWR_OK` is high (+12V in its window).
- **`DISARM` can never be refused.** The six characters `DISARM` (any case), anywhere in the input, disarm as soon as the firmware reads them. `:OUTP OFF`, `:ABORt` and `*RST` also disarm.
- **`DISARM` can be delayed.** A host that does not read its replies delays a DISARM on its own link by about 0.6 s, and by about 1.2 s if the host of another link is slow also. A radio chip that stops answering can add 1 s to 2 s, at most twice. These times were not measured on a board ([network limits](docs/CONNECTING.md#limits)).
- **A lost link does not disarm.** After a pulled USB cable, a PC in sleep, a killed script or a lost network, an ARMED board continues to pulse. The hardware stops are J11 (off 1-2) and unplugging J17.
- **Watchdog.** If the firmware hangs, the chip restarts after 3 s and comes back DISARMED (8 s while the radio of a Pico 2 W starts; the lasers are DISARMED then). `:DIAG:RES:CAUS?` then gives `WATCHDOG`. A script must send `:OUTP ON` again after each reset, and should require an operator action after `WATCHDOG`.

**Remaining hazards of a reset during a laser pulse.** The firmware cannot prevent these:

- **A watchdog reset or a firmware upload** can make that one pulse longer by an estimated 35–80 ns. Send `DISARM` before you upload firmware.
- **A debugger reset** can hold a laser pin HIGH for milliseconds. **Before any SWD session or debugger reset: send `DISARM` and open J11 (or unplug J17).** The one exception is the watchdog test in [first-board check 1](docs/FIRST_BOARD_CHECKS.md#check-1-laser-outputs), into a 50 Ω scope input with no laser driver connected.

## Clock switch (J20): 300 MHz overclock

J20 is below TP3, next to R29. Use the `ON = 300 MHz` and `OFF = 150 MHz` labels. The DIP switch
is read at start-up.

| J20 | Clock | Step | Shortest WIDTH / MARKERWIDTH that the firmware accepts |
|---|---|---|---|
| OFF (default) | 150 MHz, the rated speed of the RP2350 | 6.667 ns | 20.000 ns |
| ON | 300 MHz, twice the rated speed | 3.333 ns | 10.000 ns |

- **300 MHz is outside the specification of the RP2350.** Each chip is different. The core voltage is 1.30 V in place of 1.10 V, and the chip gets hotter.
- **Nothing detects a chip that keeps running and makes wrong timing.** J11 and the 12 V power-good gate stay the hardware stops.
- **Use WIDTH ≥ 20 ns at the outputs also at 300 MHz** (≥ 30 ns for an older driver die; see [Timing limits](#timing-limits)).
- The switch is read once at start-up. After you change it, power-cycle the board (J17 and the Pico's USB).
- After a watchdog restart the board stays at 150 MHz with the switch ON. To try 300 MHz again, power-cycle both J17 and the Pico's USB.
- A chip that hangs in the first ~1.5 s after a reset shows no serial port and stays hung (the watchdog does not run yet). The laser pins stay LOW. Set the switch OFF and power-cycle.
- Do not add a capacitor to `CLK_SEL`: an OFF switch could then read as ON. Do not add an external pull-up: the Pico has one.

**Qualify each Pico before you rely on 300 MHz.** Do this again for every replacement Pico:

1. Fit a heat sink on the RP2350. Set J20 ON and power-cycle the board.
2. Send `:DIAG:CLOC?;CLOC:MODE?`. The reply must be `300000000;"OVERCLOCK (DIP switch ON)"`. `:DIAG:VREG?` must give `1.300000000E+00`.
3. **Disconnect the laser drivers.** Connect J7 and J8 to 50 Ω scope inputs, fit J11 on 1-2 and send `:OUTP ON`. Repeat the timing points of [first-board check 1](docs/FIRST_BOARD_CHECKS.md#check-1-laser-outputs) at the finer step: `:PULS:DOUB:DEL 13 NS` gives 13.333 ns and `:PULS:WIDT 10 NS` gives 10.000 ns. (The output driver can shorten or lose a 10 ns pulse: measure it at R17 pin 1 and R18 pin 1.)
4. Soak test: run at the highest frequency and the shortest settings that you will use, in the enclosure, at the highest room temperature that you expect, for several hours (overnight is better). Set the pulse-width trigger of the scope to catch any pulse of the wrong width.
5. After the soak test, `:DIAG:WATC:RES?` must give `0` and `:DIAG:HARD?` must give `"OK"`. If one of them does not, or if the scope caught a wrong pulse, set J20 OFF and use this Pico at 150 MHz only.
6. Send `DISARM` and open J11 before you connect the laser drivers again.

## Power

```
J17 USB-C ─ U14 CH224A (asks the charger for 15 V) ─ VBUS_PD (5 V until negotiated, then 15 V)
   ├─ U15 AP63205WU buck ─ +5V_PD ─ U16 LM66100 ideal diode ─┬─ +5V = Pico VSYS ─ U9 ─ +1V8 ─ U20 VIN1
   │            Pico USB VBUS ─ Schottky diode on the Pico ──┘
   └─ Q3, U25: VBUS gate (on above ~13.3 V, off below ~12.9 V) ─ VBUS_SW
        ├─ U17 LT3065 ─ +12V ─ U13, U19 (output drivers)
        │    U18 TPS3700: window 10.6–13.3 V ─ LASER_PWR_OK ─ enable pins of U13 and U19
        └─ U24 L78M12AB ─ +12V_FAN ─ J23 (fan)

Pico 3V3_OUT ─ +3V3 ─ U20 VIN2, LED circuits
U20 TPS2116 (selected by J22) ─ +VCAM ─ U1–U6 (camera buffers), U26, D1
```

| Rail | Source | Nominal value | Feeds |
|---|---|---|---|
| `VBUS_PD` | J17 through U14 | 5 V until the PD contract, then 15 V | U15, the VBUS gate |
| `VBUS_SW` | `VBUS_PD` through Q3 | 15 V; off without a 15 V charger | U17, U24 |
| `+5V_PD` | U15 | 5.00 V ±1 % (~4.9 V while VBUS_PD is 5 V) | U16 |
| `+5V` | U16, or the Pico's USB | ~5.0 V (~4.7 V from the Pico's USB alone) | Pico VSYS, U7, U8, U10, U9, D2 |
| `+12V` | U17 | 11.8 V (11.54–12.05 V) | U13, U19, U18 |
| `+12V_FAN` | U24 | 12 V | J23 |
| `+1V8` | U9 | 1.8 V (±2 %) | U20 |
| `+3V3` | Pico 3V3_OUT (pin 36) | 3.3 V | U20, U21–U23, D4–D6, pull-ups |
| `+VCAM` | U20 | 1.8 V (J22 open) or 3.3 V (J22 fitted) | U1–U6, U26, D1 |

What operates with each supply:

| Supply | Logic, cameras | Laser outputs, J12, fan |
|---|---|---|
| 15 V charger on J17 | on | on |
| 5 V, 9 V or 12 V charger on J17 | on | **off:** the VBUS gate does not switch on, so +12V and the fan have no supply (calculated) |
| Pico's USB only | on | **off** |

- With both supplies connected, J17 carries the load. No current goes back into the USB host.
- To restart the board, unplug both J17 and the Pico's USB.
- If U17 fails short, +12V goes to 15 V (~6.3 V into an LDP-V trigger input). U18 then switches the outputs off at 13.3 V.
- **Do not remove or replace the 1.8 V regulator U9** with another voltage. The parts that you must not replace are in [Manufacturing](docs/MANUFACTURING.md#parts-that-you-must-not-replace).

## Mechanical data and enclosure

Positions are as seen from the top side, with the board landscape (160 mm wide, 100 mm tall).

| Item | Value |
|---|---|
| Board | 160.0 × 100.0 × 1.6 mm. All parts are on the top side. |
| Mounting holes MH1–MH4 | M3, not plated, one in each corner: 4 mm from the 100 mm edges, 6 mm from the 160 mm edges, centres 152 × 88 mm apart |
| Copper around the holes | none within 3 mm. An M3 washer (7 mm) at MH2 clears the body of J7. |
| 160 mm edges | Card-guide border of IEC 60297-3 (2.5 mm). One part is in it: R70, whose pads start 2.2 mm from the top edge, near J22. R70 carries +3V3 and the camera-level select line: a grounded metal guide that touches it can short the 3.3 V supply or set all camera ports to 3.3 V. Zone copper goes to 0.5 mm from the edges, under solder mask. |
| Camera headers J1–J6 | 15 mm pitch, vertical: the ribbons go up. J1 starts 9.3 mm from the left edge and J6 ends 65.8 mm from the right edge. |

**Panel cut-outs** (distances from the top 160 mm edge; heights above the top of the board)

| Edge | Item | Centre from the top edge | Notes |
|---|---|---|---|
| left | Pico micro-USB | 20.50 mm | about 13 mm up (on the sockets). The receptacle face is 0.285 mm past the edge. |
| left | TP3 | 34.46 mm (GND) and 37.00 mm (1 MHz) | The pins end 0.96 mm inside the edge: no cut-out, reach it from above. |
| right | J7 / J8 / J12 (BNC) | 20.445 / 40.130 / 60.450 mm | Axis about 6.6 mm up, barrels about 20.6 mm past the edge. Thread 1/2-28UNEF, D-hole. |
| right | J17 (USB-C) | 79.50 mm | flush with the edge, on the board surface |

- Measure the positions on the first assembled board before you cut a panel. The right panel is seen from outside: mirror the drawing if you draw it from inside.
- Make each USB cut-out large enough for the overmould of the cable plug (USB-C: up to 12.35 × 6.5 mm; measure your micro-USB cable).
- **BNC panel nuts:** the BNC housings are plastic, so fit the nuts to take the bayonet torque. The housing front is 0.32 mm behind the board edge. With the panel against the board edge, fit a 0.3 mm shim washer on each barrel, between the housing and the panel. Without it the nut pulls on the solder joints.
- **Card guides and slots** (for example Hammond 1455N1601): leave MH1–MH4 empty, because a 7 mm washer reaches the guide border. Make sure that the guide does not touch R70. Do not remove more than 0.2 mm from the long edges.
- **Hammond 1455N1601** (values from the Hammond drawing: confirm them on a sample): slot span 100.00 ± 0.51 mm, length 160.00 ± 0.50 mm, slots 2.0 mm wide at 3.5 mm pitch. The nominal clearance to the board is zero. Use the lowest or the second slot: about 41.8 or 38.3 mm above the board. The end-bezel window is 97.1 × 48.7 mm.
- **Cable exits:** the camera cables and the E-stop wires of J11 leave through an end panel. The left edge has no connector from 38.8 mm below the top edge down to MH3 in the corner. J11 is 47.5 mm below the top edge, level with this area. A 10-way ribbon is 12.7 mm wide.
- **Reach from above:** J1–J6, J11, J18/J19/J21, J20, J22, J23 and TP3.
- **LEDs** point up. For a view from outside, use a window in the lid or light pipes.
- **Keep-out:** the Pico covers the area between and over J14 and J15.

## Files

Hardware files only. The other files of the repository are in the [README](README.md).

| Path | Contents |
|---|---|
| `PiEBV_Pico.kicad_pro`, `.kicad_sch`, `.kicad_pcb` | KiCad project, schematic and board, Rev 4 |
| `libs/`, `sym-lib-table`, `fp-lib-table` | project symbols and footprints |
| `fab/PiEBV_Pico_Gerbers.zip`, `fab/gerbers/` | Gerbers, drill files (plated and unplated) and job file. The directory also has the drill maps. |
| `fab/PiEBV_Pico_BOM.csv` | master parts list, with design notes for each part |
| `fab/jlc/PiEBV_Pico_JLC_BOM.csv`, `fab/jlc/PiEBV_Pico_JLC_CPL.csv` | parts list and placement file for JLCPCB |

| Page | Contents |
|---|---|
| [docs/MANUFACTURING.md](docs/MANUFACTURING.md) | board data, parts that you must not replace, assembly by hand |
| [fab/jlc/JLC_ORDER.md](fab/jlc/JLC_ORDER.md) | the JLCPCB order checklist |
| [docs/FIRST_BOARD_CHECKS.md](docs/FIRST_BOARD_CHECKS.md) | the checks for a new board |
| [docs/EVK4_HARNESS.md](docs/EVK4_HARNESS.md) | the harness for Prophesee EVK4 cameras |
| [docs/DESIGN_NOTES.md](docs/DESIGN_NOTES.md) | reasons, analysis, layout, history. Read it before you edit the KiCad files. |
