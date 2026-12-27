# PiEBV design: history of the board and the firmware

This page holds what is not true for the present board and firmware any more: the earlier board
revisions, the old command names and the changes. The present board is Rev 4.
Back to: [hardware reference](../../Hardware.md) · [design notes index](../DESIGN_NOTES.md)

**Contents:** [Rev 2 board with this firmware](#rev-2-board-with-this-firmware) ·
[Board revisions](#board-revisions) · [Rev 2 changes](#rev-2-changes) ·
[Rev 3 changes](#rev-3-changes) · [Before the VBUS gate](#before-the-vbus-gate) ·
[Old text commands and STATUS keys](#old-text-commands-and-status-keys) ·
[Earlier firmware behaviour](#earlier-firmware-behaviour) ·
[Fabrication checks of December 2026](#fabrication-checks-of-december-2026) ·
[Copper fingerprints and Gerber packages](#copper-fingerprints-and-gerber-packages) ·
[Earlier notices](#earlier-notices)

---

## Rev 2 board with this firmware

This firmware is for board Rev 4. Neither Rev 3 nor Rev 4 has a trigger jumper (J10): the commands `:OUTP:TRIG:SOUR`
and `:OUTP:EXTS:OFFS` set what the camera trigger and External Sync Out (J12) carry, the firmware
drives J12 from GP9, and the board measures the time from the camera trigger to J12 itself
(`:OUTP:EXTS:CAL?`). On a Rev 2 board:

- **Never fit a shunt across all three pins of J10.**
- J10 must be on 2-3 with this firmware. 2-3 is the marker, 1-2 is the Laser 1 pulse. If the cameras get
  no trigger, check that J10 is on 2-3.
- GP9 is not connected. J12 is a hardware copy of the camera trigger line, and `:OUTP:EXTS:OFFS` has no
  effect. The offset between J12 and the camera trigger cannot be corrected. The measured offset is only
  written on the silkscreen.
- `:OUTP:EXTS:CAL?` gives error -241 (`no phase detector signal on GP26: …`), because the board has no
  phase detector. The calibration is not available.
- J10 pin 1 is a scope point for the Laser 1 pulse from the Pico (GP13), for example for the `DISARM`
  latency check.

**Rev 4 changes:** J18, J19 and J21 are SPDT slide switches, and J20 is an SPST DIP switch. The Vcam
selector J22 remains a jumper. See [REROUTE.md](REROUTE.md) for the Rev 4 manual-edit boundary.

A Rev 3 board with firmware for the Rev 2 board gives no pulses on J12, because that firmware does not
drive GP9. Load the current firmware.

More differences for a Rev 2 board:

- The camera trigger settings replace the jumper J10: `:OUTP:TRIG:SOUR MARKer` is J10 on 2-3, and
  `:OUTP:TRIG:SOUR CH1` is J10 on 1-2.
- Combined mode: on a Rev 2 board, J10 on 1-2 gave the cameras both pulses. On Rev 3 the cameras get
  one pulse for each pair, also with `:OUTP:TRIG:SOUR CH1`.
- `:OUTP:EXTS:CAL` gives one of the two -241 errors of the calibration, because GP26 is not connected.
- The firmware for the Rev 2 board had a limit of 5 steps where the present firmware has 13 steps
  (`DELAY <= 1/FREQ - WIDTH - 13 cycles`, MARKERWIDTH, PIXLEAD).
- J10 1-2 puts the CH1 pulse on the trigger net through R19 (100 Ω). A shunt across all three pins
  ties GP13 (through R19) to GP11. With J10 on 1-2 the trigger net loads the CH1 line: the Laser 1
  pulse then comes later than the Laser 2 pulse, by an amount that depends on the jumper.
- With J10 on 1-2 and `:OUTP:COMB ON`, J12 carries both pulses: 67 % duty, and 1.45 W in R30 into a
  shorted BNC. (Rev 3: at most 50 % and 1.08 W.)
- Rev 3 has no monitor header for the laser pulses in place of J10 pin 1.
- On a Rev 1 board, GP17 (`ARMED_LED`) is not connected.
- With a charger that does not give 15 V, the +12V rail and the fan of a Rev 2 board get a lower
  voltage: see [Before the VBUS gate](#before-the-vbus-gate).

## Board revisions

| Board | Date | Source | Notes |
|---|---|---|---|
| Rev 1, 126 × 126 mm | – | commit `3883378` | Hand layout |
| Rev 1, EuroCard 160 × 100 mm | – | commit `4381eab`, [`tools/eurocard`](../../tools/eurocard/README.md) | Same schematic, new placement and routing |
| Rev 2 | 2026-11-12 | [`tools/rev2`](../../tools/rev2/README.md) | [Rev 2 changes](#rev-2-changes); its copper is in [REV2_LAYOUT.md](REV2_LAYOUT.md) |
| Rev 2, routed again | 2026-12-03 | branch `pcb-reroute`, `tools/reroute` | New placement, all tracks new, VBUS gate |
| **Rev 3** | 2026-12-04, silkscreen and field corrections 2026-12-05 | `tools/reroute` | [Rev 3 changes](#rev-3-changes); the previous board, [REROUTE.md](REROUTE.md) |

An early board had an external input for the camera pixel reset (U12) and a header J16. The change of
2026-10-31 removed U12, R5, C8 and J16: PiEBV alone controls the pixel reset.

The first version of the fan supply used a CJ78M12 regulator. The ST
part replaced it, because the ST data sheet states the protection functions. The footprint and the
pinout are the same.

## Rev 2 changes

The differences between Rev 1 and Rev 2. Support for the Prophesee EVK4 (J22) came with Rev 2.

| Item | Rev 1 | Rev 2 |
|---|---|---|
| Camera I/O level | 1.8 V only (U9) | `+VCAM`: 1.8 V with J22 open (default), 3.3 V with J22 fitted. U20 (TPS2116 power mux) selects the rail: VIN1 = +1V8, VIN2 = +3V3. R34 and R70 (10 kΩ each, in parallel) pull the select pin PR1 up to +3V3 (1.8 V); a shunt on J22 pulls it low through R35 (3.3 V). R51 discharges `+VCAM`. D1 shows 3.3 V (a blue LED at first; the present part is white, see [part changes](PARTS.md#part-changes-that-decreased-the-loading-fees)). See [+VCAM](POWER.md#vcam-the-camera-signal-supply). |
| Cameras | IDS uEye EVS | IDS uEye EVS (1.8 V), or Prophesee EVK4 (3.3 V) with the [EVK4 harness](../EVK4_HARNESS.md) |
| Series resistors in the camera lines | none | R52–R69, 47 Ω 1 %, 0805: one in each Sync, Trigger and TDRSTN line, between the buffer output and the camera header pin. They are the source termination of the camera cable. See [Camera line series resistors](SIGNALS.md#camera-line-series-resistors). |
| Status LEDs | none | D2 12 V good, D3 ARMED, D4/D5/D6 output activity of Laser 1 / Laser 2 / External Sync Out. See [Status LEDs](SIGNALS.md#status-leds). |
| Firmware pin | – | GP17 = `ARMED_LED` (output, high while ARMED) |
| Third copper layer (In2.Cu) | one +5 V plane | islands: +5V, +3V3, +1V8, +VCAM, +12V, in a GND fill. See [Power islands of Rev 2](REV2_LAYOUT.md#power-islands-in2cu). |
| Test pads | TP3 only | TP4–TP9: +12V, +5V, +3V3, +1V8, +VCAM, GND |
| U9, C6, C7 | beside the camera buffers | in the supply block at the top centre, beside U20 |
| Cooling fan header | none | J23 (1×2 header): pin 1 = `+12V_FAN`, pin 2 = GND, for a 2-wire 12 V DC fan, 200 mA maximum. U24 (ST L78M12AB, TO-252-2) makes `+12V_FAN` from VBUS_PD, with C37 and C38 (1 µF). D7 (1N4148W) is in parallel with U24, from the output to the input. The fan supply does not use the +12V rail of the laser drivers. The fan is always on while VBUS_PD is 15 V. See [Fan supply](POWER.md#fan-supply-u24-j23). |
| Parts | 84 placed | 154 placed, plus 6 test pads |
| Finest pitch | 0.65 mm | 0.5 mm (U20, SOT-583) |
| Camera line lengths (buffer pad to resistor pad in Rev 2) | group spreads 1.18 / 2.47 / 1.37 mm (Sync / Trigger / TDRSTN, buffer pin to header pin) | `Sync1`–`Sync6` 74.082 mm, `Trigger1`–`Trigger6` 43.584 mm, `TDRSTN1`–`TDRSTN6` 51.472 mm. The spread in each group is 0.000 mm (below 0.001 mm). The stubs from the resistors to the header pins are equal in each group. |
| Routing | – | The Rev 1 camera copper is removed. The camera lines are routed again, from the buffer to the series resistor. See [Routing of Rev 2](REV2_LAYOUT.md#routing). |
| Copyright mark | – | Front silkscreen, lower left: `PiEBV Rev 2  (C) 2026 Louis M. Edelman, Chris Willert` and `OCL v1.1 + RnD v1` (1 mm text). The licence of the repository is the Open Community License v1.1 with the add-on condition Research & Development v1 (`LICENSE`). |

Rev 2 is made from the Rev 1 board by `tools/rev2` ([README](../../tools/rev2/README.md)). The laser pulse lanes and the
output block keep their Rev 1 copper. The camera lines do not: `tools/rev2/build.sh` removes the
Rev 1 camera copper and routes these lines again.

## Rev 3 changes

### The board was placed and routed again

1. **Schematic.** One A2 sheet, drawn again in framed blocks. The netlist is the same as before,
   with these exceptions: the VBUS gate (7 pins moved from `VBUS_PD` to `VBUS_SW`, 9 new parts) and
   three new capacitors (C40, C41 at U16; C42 at U10).
2. **VBUS gate.** See [VBUS gate](REROUTE.md#vbus-gate-q3-u25).
3. **Placement.** Camera headers J1–J6 at 15 mm pitch from x = 143. The power input group (J17,
   U14, buck, fan supply, VBUS gate) at the bottom right. The camera buffers U1–U6 and C1–C3 moved
   so that the camera lines leave the buffers without crossings. U16 moved to the +5V island (see
   [Power islands](REROUTE.md#power-islands-in2cu)).
4. **Routing.** All tracks are new.

**Board revision 3 (2026-12-04).** Rev 3 is the re-routed Rev 2 board without the trigger jumper
J10 and the resistor R19, and with the new resistor R77 (4.7 kΩ 0805). The pull-downs R9, R17, R18 and R77 are 4.7 kΩ (C17673, the BOM line of R23). The
silkscreen shows `PiEBV Rev 3`. The order is described in
[JLC_ORDER.md](../../fab/jlc/JLC_ORDER.md).

What was different for an order (2026-12-04):

- **Positions.** The power input group is now at the bottom right: J17 (USB-C) is on the right
  board edge below the BNC J12, with U14, the buck (U15, L1) and the fan supply (U24, D7, J23)
  near it. The camera headers J1–J6 are at 15 mm pitch from the bottom left. 49 parts moved. The
  Pico sockets, TP3, the BNCs, the LEDs and all parts at the top did not move.
- **New parts (12):** the VBUS gate Q3, U25, R71–R76, C39, and the capacitors C40, C41 (at U16)
  and C42 (at U10).
- **Rev 3:** J10 and R19 are removed, and R77 is new. The firmware selects the camera trigger
  source and drives External Sync Out (J12) from GP9 (`docs/design/REROUTE.md`, section Rev 3).
- **Rev 3, J12 self-calibration:** U26, R78–R82 and C43–C46 are new (10 parts, one new BOM
  line: U26). See `Hardware.md`, section J12 self-calibration.
- **Files:** JLC BOM 60 lines (the header line and 59 part lines), placement file 175 part rows.
  `tools/jlc_cpl` read JLC's footprint of 172 of the 175 parts on this board. JLC has no
  footprint for R25, R26 and R31 (C7209419, 2512): their rotation 0 is by convention, as for
  R6, R7 and R30. Check that each of the three lies on its two pads in the placement preview.

### The trigger source moved from a jumper to the firmware

The jumper J10 and the resistor R19 are removed. The firmware selects the source of the camera
trigger, and External Sync Out (J12) has its own Pico pin. The silkscreen shows `PiEBV Rev 3`.

| Signal | Rev 2 | Rev 3 |
|---|---|---|
| Camera trigger (U5 input) | `PWM_TRIG_TAP`, from J10: GP11 (marker) or GP13 through R19 (Laser 1 pulse) | `PWM_Trig`, GP11 directly. The firmware makes the marker or a copy of the Laser 1 pulse |
| External Sync Out (U19 input) | `PWM_TRIG_TAP`, a hardware copy of the camera trigger | `EXT_SYNC_GPIO`, GP9 (J14 pad 12). The firmware sets the offset to the camera trigger |
| Laser 1 pulse line (GP13) | branch to R19 and J10 | no branch to a jumper |

- **Parts.** Removed: J10, R19. New: R77 (4.7 kΩ, `EXT_SYNC_GPIO` to GND). R9 (`PWM_Trig` to GND)
  moved to the U5 input.
- **Pull-down values.** R9, R17 and R18 changed from 10 kΩ to 4.7 kΩ, and R77 is 4.7 kΩ
  ([reason](SIGNALS.md#trigger-source)). With these changes the board had 175 footprints, and 165 were
  placed parts (185 and 175 with the J12 self-calibration).
- **`EXT_SYNC_GPIO`** runs parallel to `_PULSE_OUT_CH2` with a gap of 0.225 mm. The earlier `PWM_Trig`
  track had a gap of 0.325 mm there, so this gap is 0.1 mm smaller.
- **Balance stub on CH2 (removed).** On Rev 2 a branch of 22.34 mm (a U shape below the lane; 22.78 mm on
  the board before the re-route) went from the CH2 lane to R18. Its capacitance balanced the
  R19 / R17 / J10 branch on CH1. CH1 has no such branch on Rev 3, so the stub is not necessary.
- **Other nets that the router changed.** The routes of these nets are different from Rev 2,
  because the new tracks took their space: `LASER_PWR_OK` (116.4 to 122.1 mm, new path at
  x = 237.5 mm), `Net-(U17-ADJ)` (the LT3065 feedback node: 9.47 to 11.73 mm, two new vias and a
  short B.Cu section to cross `LASER_PWR_OK`), `Net-(U15-SW)` (7.13 to 8.62 mm), `+5V_PD`
  (around R77), and the Pico end of `PWM_1MHz` (approximately +0.2 mm; this net is common to
  all cameras, so the camera-to-camera timing does not change). Some jumper nets have one via
  more or less. The via total was 238, as before, but some via positions are different. DRC
  passes. The effect of the longer feedback and switch nodes on U17 and U15 was not analysed.
- **Skew.** CH1 minus CH2 at U7/U8: -0.026 to -0.017 ns on Rev 3, and -0.021 to -0.001 ns on Rev 2 with
  J10 on 2-3.
- **Silkscreen.** The J10 texts and the field `J12-TRIG OFFSET (MEASURED)` are removed. The firmware
  keeps the offset.
- **Checks.** DRC with zones filled again: 0 violations, 0 warnings, 0 unconnected items, 0 parity
  differences. ERC: 0. Camera line lengths: unchanged. Drill files against the board: equal
  (126 holes of 1.0 mm; three fewer than Rev 2, because J10 is removed).
- **Tools.** `tools/reroute/prune_pcb.py` removed J10, R19 and their texts from the start board.

### The J12 self-calibration was added

- **Parts (10 new).** U26, R78–R82 and C43–C46. The silkscreen texts of R20 and C22 moved to make space.
- **Copper before this change** (Rev 2, routed again): 238 vias, 111 of them GND; tracks 2004 mm on F.Cu and
  1141 mm on B.Cu. Islands: +5V 3577 mm², +3V3 1169 mm², +VCAM 864 mm² (15 vias), +12V 620 mm², VBUS_SW
  459 mm², GND 7826 mm². `PWM_1MHz` had 58.8 mm on B.Cu above the +5V island. Parallel runs of different
  signals: `CH1_J10` with `_PULSE_OUT_CH1` 5.1 mm at 0.42 mm (the same signal behind R19), `CH2_GATED` with
  `LASER_PWR_OK` 4.5 mm at 0.47 mm, `PWM_Trig` with `_PULSE_OUT_CH2` 4.1 mm at 0.33 mm, and `CH1_DRIVE` with
  `SYNC_SENSE` 3.0 mm at 0.43 mm.
- **Nets that the router changed.** `PWM_Trig` 58.80 to 60.66 mm (still F.Cu, no via). `PWM_1MHz`
  69.09 mm with 1 via to 71.93 mm with 2 vias (this net is common to all cameras).
  `EXT_SYNC_DRIVE_RAW` 12.3 to 20.3 mm (it has the branch to R79 now). The via total is 249.

### The first values of the VBUS gate

The first values (R71 100 kΩ, R72 24 kΩ, a 2 % reference, no hysteresis) gave a range of approximately
12.4 V to 13.8 V, and Q3 could be partially on near the threshold. This is why the values changed.
Without R76 the voltage of `VBUS_SW` was not defined while Q3 is off. With 1 % resistors
for R71 and R72 the highest on threshold was 13.83 V, and the margin was approximately 0.2 V.

### Simulation: the board before and after the re-route

| Result | Before the re-route | Rev 2, routed again |
|---|---|---|
| CH1 − CH2 skew at U7/U8, 4 mA GPIO, J10 on 2-3, R19 = 100 Ω (rise, fall) | 0.000 to 0.023 ns | −0.019, −0.010 ns |
| CH1 − CH2 skew at J7/J8, same conditions (rise, fall) | 0.013 to 0.022 ns | 0.012, 0.017 ns |
| Camera trigger arrival, spread over J1–J6 (2 m cable, fast corner) | 30 ps | 10 ps or less |
| Sync arrival, spread over J1–J6 | 70 ps | 10 ps or less |
| IDS input peak, 1.8 V, on-board 47 Ω, 2 m (Sync / Trigger / TDRSTN) | 2.16 / 2.17 / 2.16 V | 2.20 / 2.16 / 2.16 V |
| IDS lowest level after a falling edge (Sync / Trigger / TDRSTN) | — | −0.37 / −0.32 / −0.32 V |
| EVK4 input peak, 3.3 V, on-board 47 Ω (Sync / Trigger) | 3.82 / 3.77 V | 3.82 / 3.80 V |
| EVK4 lowest level after a falling edge (Sync / Trigger) | −0.92 / −0.88 V | −0.91 / −0.91 V |
| J12 delay from GP11, 50 Ω, typical, rising | 21.53 ns | 21.47 ns |

- **Overshoot and undershoot at the camera** are the same on both boards, to 0.04 V. With
  0.2 mm camera lines (the first routing of this branch) the EVK4 undershoot was −1.04 V.

**Fault of an earlier script version.** `Ckt.cam_net` of `signal_sim.py` took the first resistor pad of a camera net. With
the R78.1 pad on `Trigger6` that put R63 at the tap, which left 52.7 mm of the line as an open stub and made line 6 about
0.2 ns early in the result. A run of that version is not valid for a board with the tap (Rev 3).

## Before the VBUS gate

On the board before the re-route, U17 (+12 V) and U24 (fan) were on `VBUS_PD`, without a gate. A charger
that does not give 15 V then gave these voltages:

| `VBUS_PD` | +12V | Laser outputs and J12 | Fan |
|---|---|---|---|
| 5 V (before the PD agreement, or a 5 V-only charger) | about 4.7 V | off (U18: undervoltage) | about 3 V: normally does not turn (not guaranteed for every fan) |
| 9 V charger setting | about 8.7 V | off (U18: undervoltage) | about 7 V: turns slowly |
| 12 V charger setting | below ~11 V | off (U18: undervoltage) | about 10 V: turns slowly |

No hazard to U24 was identified on the lower voltages. The possible 9 V case is why the +12 V rail was
set well above 9 V. The capacitors C12, C11, C16 and C37 were all on `VBUS_PD`: 13 µF nominal (12 µF
before the fan supply).

## Old text commands and STATUS keys

The firmware before the change to SCPI used text commands (`FREQ`, `WIDTH`, `ARM`, `STATUS`, `WIFI ON`
and others).

The text commands of earlier firmware are gone. They give error -113. Use these commands:

| Old command | New command |
|---|---|
| `FREQ 15` | `:FREQ 15` (hertz, as before) |
| `WIDTH 100` | `:PULS:WIDT 100 NS` (a number without a suffix is in seconds) |
| `DELAY 10000` | `:PULS:DOUB:DEL 10000 NS` or `:PULS:DOUB:DEL 10 US` |
| `MARKERWIDTH 2000` | `:MARK:WIDT 2000 NS` |
| `COMBINE 0` / `1` | `:OUTP:COMB OFF` / `ON` |
| `PIXGATE 0` / `1` / `2` | `:PIX:GATE OFF` / `ARMed` / `ALWays` |
| `PIXLEAD n`, `PIXLAG n` | `:PIX:LEAD n NS`, `:PIX:LAG n NS` |
| `FREQ`, `WIDTH`, … (on its own: ask for the value) | `:FREQ?`, `:PULS:WIDT?`, … |
| `ARM` | `:OUTP ON` |
| `DISARM` | `DISARM` (no change), or `:OUTP OFF`, or `:ABOR` |
| `ARM?` | `:OUTP?` |
| `ID?` | `*IDN?` |
| `HELP` | `:SYST:HELP:HEAD?` |
| `STATUS` | The queries in the table below |
| `WIFI` | `:SYST:COMM:WLAN:LINK?` and the other `:SYST:COMM:WLAN` queries |
| `WIFI SSID Lab Network` | `:SYST:COMM:WLAN:SSID "Lab Network"` |
| `WIFI PASS correct horse` | `:SYST:COMM:WLAN:PASS "correct horse"` |
| `WIFI PASS` (on its own: open network) | `:SYST:COMM:WLAN:PASS ""` |
| `WIFI ON`, `WIFI OFF` | `:SYST:COMM:WLAN ON`, `:SYST:COMM:WLAN OFF` |
| `WIFI CLEAR` | `:SYST:COMM:WLAN:CLE` |

The old replies (`OK DELAY=1003 (actual …)`, `ARMED=0`, `ERR …`) are gone: settings give no reply,
and errors go into the [error queue](../COMMANDS.md#errors). The old start-up greeting is gone too.

| Old `STATUS` key | New query | Note |
|---|---|---|
| `FREQ` | `:FREQ?` | Realized value only |
| `WIDTH` | `:PULS:WIDT?` | In seconds |
| `DELAY` | `:PULS:DOUB:DEL?` | In seconds |
| `MARKERWIDTH` | `:MARK:WIDT?` | In seconds |
| `COMBINE` | `:OUTP:COMB?` | |
| `PIXGATE` | `:PIX:GATE?` | `OFF`, `ARM` or `ALW` |
| `PIXLEAD`, `PIXLAG` | `:PIX:LEAD?`, `:PIX:LAG?` | In seconds |
| `PIXRESET` | `:PIX:WIND?` | Three values in seconds |
| `ARMED` | `:OUTP?` | |
| `HW` | `:DIAG:HARD?` | `"OK"` or the reason |
| `START_PENDING_US` | `:OUTP:PEND?` | In seconds |
| `CLK` | `:DIAG:CLOC?` | |
| `CLKMODE` | `:DIAG:CLOC:MODE?` | In quotes |
| `VREG_MV` | `:DIAG:VREG?` | In volts |
| `RESET` | `:DIAG:RES:CAUS?` | |
| `RESET_RAW` | `:DIAG:RES:RAW?` | Two decimal numbers |
| `WDT_RESETS` | `:DIAG:WATC:RES?` | |
| `WDT_MS` | `:DIAG:WATC:PER?` | In seconds |
| `WIFI` | `:SYST:COMM:WLAN:LINK?` | `<state>,"<note>"` |
| `WIFI_SSID` | `:SYST:COMM:WLAN:SSID?` | |
| `WIFI_PASS` | `:SYST:COMM:WLAN:SEC?` | `WPA2` or `NONE` |
| `WIFI_AT_POWER_UP` | `:SYST:COMM:WLAN?` | |
| `WIFI_SAVED` | `:SYST:COMM:WLAN:SAV?` | |
| `WIFI_MAC` | `:SYST:COMM:WLAN:MAC?` | `""` until known |
| `WIFI_IP` | `:SYST:COMM:WLAN:IPAD?` | `""` for no address |
| `WIFI_RSSI_DBM` | `:SYST:COMM:WLAN:RSSI?` | `9.91E+37` for no value |
| `NET_PORT` | `:SYST:COMM:WLAN:PORT?` | |
| `NET_CLIENT` | `:SYST:COMM:WLAN:CLI?` | `""` for no host |
| `WIFI_PENDING` | `:SYST:COMM:WLAN:PEND?` | |
| `TX_DROPPED` | `:DIAG:TXDR?` | |
| (none) | `:DIAG:UPT?` | New: time since the board started, in seconds |

Errors that an old command gives:

- `-113,"Undefined header;…"` for everything can come from an old command (`ARM`, `STATUS`, `ID?`,
  `WIFI ON`). Use the SCPI commands.
- `-109,"Missing parameter"`: `FREQ` on its own to read the value is the old form. Add `?`: `:FREQ?`.

## Earlier firmware behaviour

- **Camera trigger while DISARMED** (firmware before commit `a5e2129`, 2026-12-25). With
  `:OUTP:TRIG:SOUR MARK` the camera trigger and J12 also ran while DISARMED. With `CH1` they ran only
  while ARMED. Now both run only while ARMED, with both sources.
- **SYNC on GP10** (firmware before commit `5dfedd5`). GP10 was the SYNC output, driven push-pull. It is
  now the input of the clock jumper J20.
- **Record of the J12 offset.** An earlier record (`PCL1`, 16 bytes at byte 128 of the EEPROM sector,
  offset in whole ns) is not read by the present firmware. No board was built with it.
- **Limits.** The limits of 13 steps (DELAY, MARKERWIDTH, PIXLEAD) were 5 steps.
- The GUI reads `:OUTP:TRIG:SOUR?`, `:OUTP:EXTS:OFFS?` and `:OUTP:EXTS:STOR?` with each status poll, so
  it needs the present firmware for board Rev 3. Earlier firmware does not have these commands.
- The network link has no connect banner.
- **Check of the network link against the firmware before it.** 1500 random inputs gave the same USB replies
  as before the network link was added (with the text commands of that time).

## Fabrication checks of December 2026

The checks of the present files are in [REROUTE.md](REROUTE.md#fabrication-check).

### Check of 2026-12-04 (Rev 2, routed again)

| Check | Result |
|---|---|
| DRC with zones filled again, schematic parity | 0 violations, 0 warnings, 0 unconnected, 0 parity differences |
| Layers in the Gerber job file | 4 copper layers, 2 mask, 2 paste, 2 silkscreen, outline; board 160 × 100 mm, 1.6 mm |
| Drill files against the board | equal: 238 holes of 0.3 mm (vias), 129 of 1.0 mm, 6 of 2.2 mm, 4 slots of 0.5 mm (J17), 4 unplated holes of 3.2 mm; all positions equal |
| Smallest track / clearance | 0.2 mm / 0.2 mm |
| Vias | all 0.6 mm pad, 0.3 mm hole (ring 0.15 mm); smallest ring of a through-hole pad 0.25 mm |
| Smallest distance between two holes (edge to edge) | 0.5 mm |
| Track and via copper to the board edge | 0.9 mm minimum (zone copper: 0.5 mm) |
| Parts | all 176 footprints on the top side; 166 placed parts; 4 mounting holes and 6 test pads are not placed |
| BOM, JLC BOM and placement file against the board | each of the 176 references is in the BOM one time; quantities correct; JLC BOM and placement file have the same 166 references; LCSC numbers equal in the two BOM files |
| Placement rotations | `tools/jlc_cpl` read JLC's footprint of all 166 parts; see `fab/jlc/JLC_ORDER.md` for the parts to check in the preview |
| Paste and mask openings of the new parts | present |
| Timing geometry after the correction below | not changed (camera lengths and extracted geometry equal) |

**Found and corrected**

- Two GND vias were 0.12 mm (hole edge to slot edge) from the milled shell slots of J17. The DRC
  of KiCad did not show this. The router now keeps each via hole 0.25 mm or more from each pad
  hole and slot (`HOLE_KEEP` in `tools/reroute/maze.py`), also for the same net. The board was
  routed again.
- The reference texts of the 12 new parts had a line width of 0.12 mm. They now have 0.15 mm.
- 16 reference texts were 0.8 mm high (the 12 new parts and C6, C7, U9, U24). They are now
  1.0 mm high with a line width of 0.15 mm, which is the minimum text height that JLCPCB gives
  for good legibility. The texts of the VBUS gate row moved 0.1 mm and 0.25 mm down, the text of
  C21 moved 0.1 mm up and the text of C41 moved 0.7 mm left, to keep the texts apart. No visible
  reference text is smaller than 1.0 mm.
- `tools/reroute/lencheck.py` stops with an error if a camera net has no track (a changed net
  name gave lengths of zero before).
- `tools/jlc_cpl/jlc_rot.js` showed the JLCPCB footprint name of Q3 as "?". It now reads the
  name from the `Name` attribute or the record title when the `Footprint` attribute is absent.
  The pad overlap is calculated only for pads at multiples of 90°; for other pads the report
  shows "overlap n/a" (no such pad is on this board).

**Found and not corrected**

- Stock: all 58 BOM lines have stock in the JLCPCB parts library (2026-12-04). The smallest
  values are U17 (39), U9 (152) and U2/U4/U6 (222); see `fab/jlc/JLC_ORDER.md`.
- `docs/design/LAYOUT.md` and the enclosure clearance values in `fab/jlc/JLC_ORDER.md` describe
  the board before the re-route (corrected since then). The positions of J17 (right edge, below J12) and J23 (bottom
  right; pin 1, `+`, is the bottom pin) are corrected in `README.md`, `Hardware.md` and
  `fab/jlc/JLC_ORDER.md`.

### Corrections before the Rev 3 order (2026-12-05)

A review before the Rev 3 order found two file faults. Both are corrected; `fab/` is
regenerated.

- **Silkscreen text.** 20 graphic texts on F.SilkS (the legend lines at J22, the rail names,
  the status names and the `+` and `−` marks at J23) were 0.8 mm high: smaller than the
  1.0 mm that JLCPCB gives for good legibility. They are now 1.0 mm, with the line width of
  0.15 mm they already had. After the change, `VCAM` moved 0.7 mm up and the text
  `J23  FAN 12V` moved 1.5 mm left, to keep the texts apart. No silkscreen text is smaller
  than 1.0 mm now.
- **Field parity.** 19 footprints (C1-C7, J1-J6, J11, R2, R3, R8, R9 and TP3) had the library
  placeholder `~` in the Datasheet field, where the schematic symbol has nothing. The field
  is now empty on the board.
- **KiCad version.** The copper files gained a hole-flash block, because this package was written by
  KiCad 10.0.6 and the previous package came from 10.0.8. That difference has no copper effect. The
  drill content is unchanged.

An independent review before the order is in
[PRE_ORDER_REVIEW_2026-12-13.md](../reports/PRE_ORDER_REVIEW_2026-12-13.md).

## Copper fingerprints and Gerber packages

1. **Copper fingerprint** (`tools/rev2/stats.py`: SHA-256 of the sorted track and via lines, first 16 digits).
   - Rev 3: `3bee017e1ebfacf9`: 1542 segments / 3321.4 mm / 249 vias / 0 duplicates.
   - Rev 2 before the re-route: `2c12e2118b08f34c`: 1468 segments / 3007.8 mm / 228 vias / 0 duplicates.
   - The Rev 1 EuroCard board (`4381eab`) gives `27ee9924ec2199bf` with this tool: 1015 segments / 2489.2 mm / 173 vias.
   - Rev 1 text quoted `98a60c3b4332d6e9` from a tool `fp.py` that is not in the repository, and 194 vias from before the stitching lattice was removed.
2. **Gerber package.**
   - The files come from the board's stored plot settings. The zip has 14 files (no drill maps).
   - The committed zip has sha256 `ff96bc69e03b1d9a472d511c6ed378e8198cb5de24b505b03a44b5b08baecb1e`.
   - The gerber files contain their creation date, so a new run of `tools/reroute/fab.sh` gives another check sum for the same board. `fab.sh` does not write the board file.
   - Note on Rev 1: the fab package and the placement file in the repository before Rev 2 were exported before the last Rev 1 layout change (C6 moved by 2.2 mm, stitching vias removed) and did not match the Rev 1 board.

The sha256 `ff96bc69…` is that of an earlier zip. The zip in the repository was made again on 2026-12-05 and
has `f535598b629d540e05ff3f156fba1f7bed51e3207b37f1179c0d8e0f1b9eff8c`.

Via counts: the Rev 1 EuroCard board had 173. The interior stitching lattice was removed on 2026-11-07,
and the count of 194 in earlier text was from before that.

## Earlier notices

These notices were at the top of the hardware reference in December 2026:

> **Re-route (2026-12-04):** the board was routed again and a VBUS gate was added. The board views
> on this page show the re-routed board. The positions and the power description on this page are
> those of the board before the re-route.
> The facts of the new board are in [docs/design/REROUTE.md](REROUTE.md).
>
> **Rev 3 (2026-12-04):** the trigger jumper J10 and the resistor R19 are removed. The firmware
> selects the camera trigger source (`:OUTP:TRIG:SOUR`) and drives External Sync Out (J12) from
> its own pin, GP9, with a stored offset (`:OUTP:EXTS:OFFS`). R77 is new. A phase detector (U26,
> R78–R82, C43–C46) on the Pico ADC pin GP26 lets the firmware measure and set that offset
> (`:OUTP:EXTS:CAL?`). This page describes
> Rev 3 in these points; it names Rev 2 where an owner of a Rev 2 board needs it.

At that time the status was: Board revision 3 (2026-12-04; Rev 2 was 2026-11-12). KiCad's design-rule check
(DRC) and electrical-rule check (ERC) give 0 errors. Not yet built. (One board has been tested since then:
see the [first-board checks](../FIRST_BOARD_CHECKS.md).)
