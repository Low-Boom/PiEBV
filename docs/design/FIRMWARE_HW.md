# PiEBV design: firmware and hardware

This page gives the firmware behaviour that the hardware depends on. **This firmware is for board Rev 3.**
For a Rev 2 board, see [HISTORY.md](HISTORY.md#rev-2-board-with-this-firmware).
Back to: [hardware reference](../../Hardware.md) · [design notes index](../DESIGN_NOTES.md)

**Contents:** [Firmware pin map](#firmware-pin-map) · [Timing limits](#timing-limits) ·
[Combined mode](#combined-mode-outputcombine-on) ·
[Camera trigger source and J12](#camera-trigger-source-and-external-sync-out-j12)
([calibration sector](#calibration-sector), [self-calibration](#self-calibration-of-the-offset),
[first-board detail](#first-board-detail-of-the-calibration)) ·
[Pixel-reset gate](#pixel-reset-gate-pixgate) ·
[Timing: what you set is what you get](#timing-what-you-set-is-what-you-get) ·
[Boot and arming](#boot-and-arming) · [Clock jumper (J20)](#clock-jumper-j20-300-mhz-overclock)

---

## Firmware pin map

The firmware (`src/`) drives CH1, CH2, TRIGGER, PIXGATE and EXTSYNC from PIO state machines (pio0:
SM0 CH1, SM1 CH2, SM2 TRIGGER, SM3 PIXGATE; pio1: SM0 EXTSYNC, because pio0 has only four state
machines), so any GPIO can be used for them. They are started with one write to pio0's CTRL
register, which also reaches pio1 (`pio_enable_sm_multi_mask_in_sync()`), so they stay exactly in
step. pio2 is left to the radio driver of the Pico 2 W. SYNC comes from the RP2350 clock generator (clk_gpout1),
which reaches only GP13, GP15 and GP21 on the Pico header (GP23–25 are used inside the Pico 2 W);
GP13 is CH1, so SYNC is on GP15. CH1/CH2 reach their pins only while
ARMED; otherwise `src/laser_gate.cpp` holds them LOW.

| Constant | GPIO | Board net | Drives |
|---|---|---|---|
| `kPinExtSync` | 9 (J14 pad 12) | `EXT_SYNC_GPIO` | U19 → J12 (External Sync Out); R77 4.7 k to GND |
| `kPinTrigger` | 11 | `PWM_Trig` | U5 → U6 → Trigger1–6; R9 4.7 k to GND |
| `kPinCh2` | 12 | `_PULSE_OUT_CH2` | U8 → U13 → J8 (Laser 2); R18 4.7 k to GND |
| `kPinCh1` | 13 | `_PULSE_OUT_CH1` | U7 → U13 → J7 (Laser 1); R17 4.7 k to GND |
| `kPinSync` | 15 (J14 pad 20) | `PWM_1MHz` | U1 → U2 → Sync1–6, and TP3. Clock generator, not PIO. |
| `kPinPixGate` | 16 (J15 pad 20) | `PIXRST_GATE` | U3.1 and U3.2 (74LVC1G04 inverter, pins 1 and 2 joined) → U4 → TDRSTN1–6; R24 10 k to +3V3. Output inverted in the GPIO block. |
| `kPinClockSel` | 10 (J14 pad 14) | `CLK_SEL` | R29 (1 kΩ) → J20.1; a shunt to J20.2 (GND) selects 300 MHz, read once at boot ([clock jumper](#clock-jumper-j20-300-mhz-overclock)). Input with the internal pull-up; no shunt reads as 150 MHz. |
| `kPinArmedLed` | 17 (J15 pad 19) | `ARMED_LED` | Q2 gate (R38 100 kΩ to GND) → D3 ([Status LEDs](SIGNALS.md#status-leds)). Plain GPIO output, high while ARMED. Status only: it gates nothing. |
| `kPinCalAdc` | 26 (ADC0; Pico pin 31, J15 pad 10) | `CAL_ADC` | An input. The phase detector of the J12 self-calibration (Rev 3 board): XOR of trigger line 6 and the J12 driver output → 10 kΩ → 0.1 µF → GP26 ([Self-calibration of the offset](#self-calibration-of-the-offset)). Analog pin: no pulls, digital input buffer off. |

**CH1 is the higher GPIO (GP13) and CH2 the lower (GP12).** The order is deliberate; don't "tidy"
them into ascending order.

`src/board.h` repeats this table as a comment. Keep the two in step: when the constants and the
schematic once drifted apart, the whole board looked dead.

### Check of the Pico socket mapping

The Pico numbers its pins like a chip: along one row from 1 to 20 (from the USB end), then **back** along the other row from 21 to 40, so pin 40 (VBUS) sits opposite pin 1. Both socket footprints on the board number their pads 1 → 20 in the same direction, so the reversal lands entirely on J15.

**Sanity check for any change here:** the Pico's ground pins pair up to a constant sum (3↔38, 8↔33, 13↔28, 18↔23, each summing to 41), so grounds land on pads 3, 8, 13 and 18 of *both* sockets, directly opposite each other. A mapping that doesn't line the grounds up across the two rows is wrong.

> **Neither ERC nor DRC can catch a mistake here.** The Pico symbol is self-consistent, and U11 (the Pico) deliberately has no PCB footprint, so DRC has nothing to compare. Check every pad against the Pico's pinout by hand after any change.

## Timing limits

The firmware (`realizeTiming()` in `src/pulse_timing.h`) re-checks the whole set of settings on
every command, using the **realized** values (after rounding to whole PIO cycles: 6.667 ns, or
3.333 ns with the [clock jumper](#clock-jumper-j20-300-mhz-overclock)). It sets
**no laser-driver ratings**: pulse width, duty and spacing depend on the attached driver (the
PicoLas LDP-V datasheets were used only for the electrical interface), so set values within your
driver's ratings. FREQ, WIDTH, DELAY, MARKERWIDTH, PIXLEAD and PIXLAG are the short names of the
settings, as in the error texts (also TRIGSOURCE and EXTSYNCOFFSET, see
[Camera trigger source and External Sync Out](#camera-trigger-source-and-external-sync-out-j12));
the commands are in the [command reference](../COMMANDS.md#timing). The checks only keep the
waveform correct:

- **Common lead of 8 cycles.** A state machine cannot start its pulse before its own start, and
  External Sync Out must be able to rise before the camera trigger. So every channel's delay word
  carries the same lead of K = 8 cycles (`kExtSyncLeadCycles`), and the External Sync Out channel
  carries K + offset. The lead is the same for CH1, CH2, the trigger and the pixel gate, so their
  relative timing does not change. It takes 8 cycles of the period. With the 5 cycles of fixed low time of
  the pulse program this gives the 13 cycles (86.667 ns; 43.333 ns at 300 MHz) of the limits below. The first pulses after a start come 8 cycles later.
- **Pulse pairs stay separate:** `DELAY ≤ 1/FREQ − 2 × WIDTH`, so CH2 ends at least one WIDTH
  before the next pair's CH1 starts. That also limits WIDTH to half the period.
- **Shortest pulse:** WIDTH and MARKERWIDTH must realize to ≥ 3 cycles (20.000 ns; 10.000 ns at
  300 MHz); 16 ns or less (at 150 MHz) is **rejected**, not rounded up. The PIO program itself needs `DELAY ≤ 1/FREQ − WIDTH − 13 cycles`,
  which only matters for widths under 13 cycles (80.000 ns or less). The error text names the limit
  that applies.
- **The marker is at most 50 % duty:** `2 × MARKERWIDTH ≤ 1/FREQ`. This is the one limit set for the
  hardware, not the waveform: J12 carries the same pulse, and the limit keeps R30's average power
  inside its rating with J12 shorted (see [Board output rating](POWER.md#board-output-rating)). With
  the default of 2 µs the frequency can thus go up to 250 kHz. The PIO
  program also needs MARKERWIDTH ≤ 1/FREQ − 13 cycles − a positive EXTSYNCOFFSET, which is the
  tighter limit only for periods under about 26 cycles. With the CH1 copy as the trigger source,
  J12 carries WIDTH: the pulse-pair rule keeps it at or under 50 % duty, MARKERWIDTH is not
  checked, and WIDTH ≤ 1/FREQ − 13 cycles − a positive EXTSYNCOFFSET.

## Combined mode (`:OUTPut:COMBine ON`)

Both pulses of every pair go to **both** laser outputs, for one light source making both PIV pulses
or two sources fired together with the same double pulse. The CH1 and CH2 state machines then each
run a two-pin copy of the pulse program (`SET PINS, 3` on GP12–GP13, identical cycle timing). The
PIO's shared output latch makes each laser pin carry CH1's pulse and then CH2's, exactly DELAY later
(checked cycle by cycle in `tools/timing_check/check_combined.py`). Each driver then sees two pulses
per period, so check its ratings; the firmware imposes none.

The one extra rule is that the pulses stay separate on the shared pins: `DELAY ≥ WIDTH + 1 PIO
cycle` (6.667 ns). At `DELAY = WIDTH`, CH2 rises on the cycle CH1 falls, the higher-numbered state
machine wins the latch, and the two pulses merge into one of 2 × WIDTH. Example: at a
WIDTH of 100 ns the DELAY must be 106.667 ns or more. `:OUTP:COMB` can only be
changed while DISARMED.

With `:OUTP:TRIG:SOUR CH1` the camera trigger and J12 carry one pulse per pair in combined mode
too: the CH1 pulse.

**Don't use a BNC tee instead.** Joining J7 and J8, or splitting one output to two drivers, gives
3–3.4 V pulses in 50 Ω mode, or 6.9 V where the pulses overlap (see [Laser outputs](SIGNALS.md#laser-outputs)).

## Camera trigger source and External Sync Out (J12)

Rev 3 has no trigger jumper. GP11 drives the camera trigger buffers (U5 → U6), GP9 drives the J12
driver (U19), and two settings do what J10 did on Rev 2.

**`:OUTP:TRIG:SOUR MARKer | CH1`** (TRIGSOURCE; default `MARK`; `*RST` sets `MARK`; not stored in
flash) sets what the camera trigger carries:

| Source | Pulse on GP11 |
|---|---|
| `MARK` | MARKERWIDTH wide, with every pulse pair, rising with CH1 |
| `CH1` | A copy of the CH1 pulse: same rise, WIDTH wide, one per pulse pair |

- **With both sources the trigger runs only while the laser pins carry pulses** (ARMED, after the
  restart hold-off; `pulseOutputRuns()` in `src/pulse_timing.h`). Otherwise GP11 and GP9 are LOW.
  `DISARM` closes the laser gate first and then stops the trigger and J12; a pulse in progress is
  cut short there, and ends at most a few cycles after the stop. The one exception is the
  [self-calibration of the offset](#self-calibration-of-the-offset), which puts its own pulses on
  both pins while DISARMED.
- As the CH1 copy the trigger state machine is loaded with CH1's own numbers. With both sources it
  rises on the same clock cycle as CH1 at the Pico pins.
- Prophesee cameras need a trigger of 500 ns or more. With `CH1` that is WIDTH ≥ 500 ns; the
  firmware does not check it.
- A change of the source restarts the pulse train (while ARMED: through the restart hold-off).

**J12 always follows the camera trigger:** same source, same width, same gating. pio1 SM0 runs the
pulse program on GP9 with the trigger's numbers and a delay word of 8 cycles + offset.

**`:OUTP:EXTS:OFFS <time>`** (EXTSYNCOFFSET; default 0) is the time of the GP9 edge after (+) or
before (−) the GP11 edge.

- The firmware keeps the value as sent, in femtoseconds (`extSyncOffsetFs`). It does not round it
  to whole ns. `extSyncOffsetCycles()` in `src/pulse_timing.h` rounds it one time, to the nearest
  clock cycle (6.667 ns; 3.333 ns at 300 MHz). A tie (exactly half a cycle) rounds away from 0;
  the other fields round a tie up, which is the same for a positive value. So each value below
  8.5 cycles realizes: `-56.6 NS` at 150 MHz is 8.49 cycles and gives −8 cycles, and `1.6 NS` at
  300 MHz is 0.48 cycle and gives 0. `-11.4 NS` is 1.71 cycles and gives −2 cycles (−13.333 ns);
  `-10 NS` is exactly 1.5 cycles and also gives −2. A value with decimals below 1 fs goes to the nearest fs first.
  The query returns the realized value, with its sign.
- Range: ±8 cycles (±53.333 ns; ±26.667 ns at 300 MHz). A value outside it is rejected with
  `EXTSYNCOFFSET must be within +-8 cycles (+-53.333 ns)`.
- It is a calibration of the board (the J12 driver and the camera buffers have different delays),
  so it is stored in flash and `*RST` keeps it. The flash holds the value as sent, in fs, so the
  value has the same meaning at both clocks. See [Calibration sector](#calibration-sector).
- The setting is refused while ARMED or while a laser start is pending (the flash write stops the
  command loop for a moment). Flash is written only at 150 MHz: at 300 MHz the offset is in use
  until power-off and the command gives error 101 (`Set-up not stored`).
- A stored offset that is outside ±8 cycles at the present clock (stored at 150 MHz, read at
  300 MHz, for example 40 ns) is not used: the offset is 0. The error queue of the USB link gets
  error -222 (`the stored EXTSYNCOFFSET is outside +-8 cycles at this clock: 0 is used`), and
  `:DIAG:HARD?` gives the same text until you set a value.
- If pio1 SM0 cannot be claimed at boot, J12 stays LOW and everything else works.
  `:DIAG:HARD?` then gives `Sync Out off: pio1 unavailable …`.
- `:DIAG:HARD?` gives the J12 problem and the stored-offset problem together, with `; ` between
  them, if the board has both. Neither of the two stops the pulse outputs. They follow an
  `outputs not started: …` or `outputs stopped: …` text in the same way.

Both blocks are started and stopped by one write to pio0's CTRL register (RP2350 datasheet, PIO
CTRL: `NEXT_PIO_MASK`, `NEXTPREV_SM_ENABLE`, `NEXTPREV_SM_DISABLE`, `NEXTPREV_CLKDIV_RESTART`).
The cycle model in `tools/timing_check/check_extsync.py` takes the start of both blocks as the
same clock cycle. That is not measured on a board. A fixed difference between pio0 and pio1 would
be a whole number of cycles and would be part of the measured J12 offset
([first-board check 4](../FIRST_BOARD_CHECKS.md#check-4-external-sync-out-j12)).

### Calibration sector

The offset has a flash sector of its own (`src/cal_store.h`, `src/cal_store.cpp`). The Wi-Fi
set-up is in a different sector. The flash erases only whole sectors of 4096 bytes, so a write of
one set-up cannot erase the other one, also if the power fails during the write.

| Flash address (4 MB flash) | Contents |
|---|---|
| `0x10000000`–`0x103FDFFF` | The firmware image. The linker's `FLASH` region ends at `0x103FE000`. |
| `0x103FE000`–`0x103FEFFF` | The calibration sector |
| `0x103FF000`–`0x103FFFFF` | The core's EEPROM sector: the Wi-Fi set-up |

- `platformio.ini` reserves the sector with `board_build.filesystem_size = 4096`. The build then
  gives the core's filesystem region (`_FS_start` to `_FS_end`) this one sector and makes the
  linker's `FLASH` region 4096 bytes shorter (4186112 bytes). An image that is too large does not
  link. The firmware does not use a filesystem, so no other code writes the region.
- The firmware checks the layout at each start (`cal::layoutProblem()`): `_FS_start` is
  `0x103FE000`, `_FS_end` and `_EEPROM_start` are `0x103FF000`, and `__flash_binary_end` is not
  above `0x103FE000`. If one is wrong, the firmware does not read or write the sector, uses the
  offset 0, and `:DIAG:HARD?` gives `EXTSYNCOFFSET cannot be stored: …` (error -314 at start),
  and a new offset gives error 101. `static_assert`s in `cal_store.h` and `cal_store.cpp` check the flash size and the two sector
  offsets.
- Bluetooth is off, so the core's Bluetooth key store (two sectors inside the image) is not in the
  image. If it is linked in, it is below `__flash_binary_end` and the same check applies.
- The core's update stub (`ota.o`, at the start of each image) mounts LittleFS read-only on the
  filesystem region at each start and looks for an update command file. The calibration records
  are not a LittleFS: `lfs_mount()` from the core's LittleFS source gives `LFS_ERR_CORRUPT` for an
  erased sector and for sectors of records (a host test, not a board test).
- Do not use `pio run -t uploadfs`: it writes a filesystem image over the sector. A firmware
  upload (UF2 or picotool) writes only the image.

The sector is a log of 256 slots of 16 bytes:

| Bytes | Contents |
|---|---|
| 0–3 | Magic `PCL2` |
| 4–11 | The offset in fs, signed 64-bit, little-endian (at most ±1 µs) |
| 12–15 | CRC-32 of bytes 0–11 |

- A new value goes into the first slot after the last slot that is not erased. The last valid
  record is the value. An erased sector is offset 0.
- A write programs 16 bytes and erases nothing. The record before it stays valid until the new
  record is complete: if the power fails during the write, the board has the old value at the
  next start.
- If a slot after the last valid record is not erased and is not a record (a write that did not
  finish, or damage), the firmware uses the last valid record and reports error -314 at start
  (`the stored EXTSYNCOFFSET: the last write is damaged or did not finish, the value before it is
  used; send :OUTP:EXTS:OFFS again`). The next `:OUTP:EXTS:OFFS` writes a new record after that slot.
- If the sector has data but no valid record, the offset is 0 and error -314 says
  `the stored EXTSYNCOFFSET cannot be read: 0 is used; send :OUTP:EXTS:OFFS again`.
- The firmware erases the sector only when all 256 slots are used, and then writes slot 0. This is
  the one write in 256 where a power failure (between the erase and the write) leaves no record:
  the next start then has offset 0 and no error. One sector does not permit a safer sequence.
- The firmware writes nothing if the flash already holds the value, or if the value is 0 and the
  sector is erased. After each write it reads the sector again and compares; a difference gives
  error 101 (`the flash write failed`).
- The write uses the measures of the core's `EEPROM.commit()`: interrupts off and the second core
  idle (this firmware does not start it) while `flash_range_erase()` and `flash_range_program()`
  run from RAM. The radio driver waits for that time, as it does for a write of the Wi-Fi set-up.
  A record write is one page program, which is much shorter than a sector erase. The two times
  were not measured on a board.
- `tools/cal_check` checks the record, the scan and the write sequence on a computer.

### Self-calibration of the offset

`:OUTP:EXTS:CAL` and `:OUTP:EXTS:CAL?` let the board measure the J12 offset and set it
(`src/extsync_cal.h`, `calibrateExtSync()` in `src/main.cpp`). The user's view is in
[COMMANDS.md](../COMMANDS.md#external-sync-out-calibration). **Nothing in this section is measured
on a board.** The numbers are design values, and the thresholds of the fit can need a change after
the first board.

**The phase detector (Rev 3 board).** One XOR gate (74LVC1G86, supply +VCAM) has these inputs:

- camera trigger line 6 at the output of its buffer, through 750 Ω;
- the output of the J12 driver (12 V swing) through a compensated divider (to approximately 3.8 V).

Its output goes through 10 kΩ and 0.1 µF to GND (time constant 1 ms) to GP26 (ADC0, net
`CAL_ADC`). So the voltage on GP26 is

    V = V0 + VCAM × (time that the XOR output is high in one period) / period

The camera trigger and the J12 pulse have the same width. If J12 is later than the trigger by x
(positive or negative), the XOR output is high for |x| at the rising edges and for |x| at the
falling edges. x = D + n × T, where D is the analog difference of the two paths at offset 0, n is
the offset in cycles (−8 to +8) and T is one clock cycle. So V as a function of n is a V shape:
two straight arms with opposite slopes, and the lowest point is at n0 = −D / T. One step of n
is exactly T. Thus the n axis is the time scale, and the fit needs no value for VCAM, for the
ADC gain or for V0.

**The measurement set** (`extSyncCalRealize()`):

| Item | Value | Reason |
|---|---|---|
| Trigger source | MARKer | The pulse width is then a setting of its own. The calibration starts the trigger and J12 itself, while DISARMED |
| Period | 64 cycles (427 ns, thus 2.3 MHz; 213 ns at 300 MHz) | A short period gives a large slope: VCAM × 2 / 64 for each cycle, 103 mV at 3.3 V and 56 mV at 1.8 V |
| Trigger and J12 width | 24 cycles (160 ns; 80 ns at 300 MHz) | The XOR pulses of the two edges stay apart for \|x\| < 24 cycles. J12 has a duty of 37.5 % (the limit for R30 is 50 %). |
| Offsets | −8 to +8 cycles, 17 points | The full range of `:OUTP:EXTS:OFFS` |
| Laser channels | 3 cycles wide, 16 cycles apart | A valid load for `realizeTiming()`. The calibration does not start them. |
| Pixel-reset gate | Off | The gate state machine stays stopped: the pixels are free |

`tools/extsync_cal_check` checks that this set realizes for each offset at 150 MHz and at 300 MHz.

**The sequence** (`calibrateExtSync()`):

1. The command is refused while ARMED or while a laser start is pending (error -221), and if the
   pulse hardware or pio1 does not run (error -240).
2. For each offset: the firmware gates the laser pads LOW (they are LOW already), halts all five
   state machines with their latches LOW, loads **only** the trigger and External Sync Out, and
   starts these two together. CH1, CH2 and the pixel-reset gate stay halted. The firmware does
   not call `laser::gateOpen()`.
3. It waits 10 ms for the filter (15 ms for the first point), with the watchdog fed. Then it
   reads ADC0 512 times (2 µs for each sample) and uses the mean.
4. After the last point, **and after each failure in the sweep**, it calls
   `restartPulses(g_rt, false)`: this loads the user's pulse train again and leaves the trigger
   and J12 LOW, as always while DISARMED. The user's
   parameters are never changed during the sweep, so nothing has to be copied back.
5. `extSyncCalFit()` calculates the lowest point of the V shape. If the fit is good, the firmware
   sets the offset to −(D + `kExtSyncCalBiasFs`) through `setExtSyncOffset()`: the same checks
   and the same flash rules as `:OUTP:EXTS:OFFS` (not stored at 300 MHz: error 101). If the
   fit is not good, nothing is set and nothing is stored.

Time: 17 × (10 ms + approximately 1 ms) + 5 ms ≈ 0.2 s (calculated, not measured). The command
loop does not run in this time. This is permitted only because the board is DISARMED: no DISARM
can wait. The camera trigger lines and J12 carry the measurement pulses for this time.

**The fit** (`extSyncCalFit()`), with all levels in ADC counts:

- It uses only points that are 2 cycles or more away from the lowest point (first pass: from the
  lowest sample; second pass: from the calculated lowest point). Near the lowest point the
  response is rounded: the gate cannot make pulses shorter than 2 to 3 ns, and the two edges can
  have different delays (up to approximately 1.5 ns). Farther away the two XOR pulses together
  are 2 × |x| + a constant, where x is the **mean** of the offsets of the rising and the falling
  edges. So D is this mean. The firmware cannot measure the two edges separately. If
  they have different delays, the offset of the rising edge differs from D by half of the difference
  (design estimate: at most 0.75 ns).
- It fits a straight line to each arm and takes the point where the two lines cross. An arm with
  1 or 2 points uses the slope of the other arm with the opposite sign, and only its level is
  fitted.
- It needs one point or more on each side. So the measuring range is |n0| ≤ 6 cycles:
  ±40 ns at 150 MHz, ±20 ns at 300 MHz. The expected D is −10 to +31 ns (with margins): inside
  the range at 150 MHz, not fully inside it at 300 MHz. D is an analog value, so the value from
  150 MHz is correct at 300 MHz too, and the flash keeps it in fs.

| Check | Limit | Result if it fails |
|---|---|---|
| A point at the top of the ADC range | ≥ 4079 counts | -340, `… at the top of the ADC range (GP26)` |
| Flat: maximum − minimum | < 24 counts (19 mV) | mean < 100 counts: -241, `no phase detector signal on GP26 …`. Else: -241, `no Sync Out pulse: 15 V supply missing?` |
| One arm only (the lowest point is at an end of the range) | a straight arm with a slope ≥ 24 counts for each cycle | -340, `out of range: Sync Out is more than 6 cycles … later` (or `earlier`) |
| Slope of the long arm | ≥ 24 counts for each cycle (design: 70 at 1.8 V, 128 at 3.3 V) | -340, `… not a V shape …` |
| The two slopes | opposite sign; sizes equal within 10 % (25 % for an arm of 2 points) | -340, `… not a V shape …` |
| Largest residual of a fit point | ≤ 0.10 × slope + 2 counts | -340, `… not a V shape …` |

Without the 12 V supply (15 V charger on J17), U19 is off and the J12 input of the detector stays
low. The XOR output is then the trigger pulse for all offsets (37.5 % of VCAM): flat.

**Limits of the result:**

- The detector compares the signals on the board, at the buffer output and at the driver output.
  The connectors and the cables are not in the measurement. `kExtSyncCalBiasFs` in `src/board.h`
  is the fixed difference between the detector inputs and the connectors. It is added to the
  measured value. Its value is 3 460 000 fs (3.46 ns): the typical result of the simulation
  of the board for J21 on 1-2, the mean of `+VCAM` 1.8 V (3.60 ns) and 3.3 V (3.31 ns)
  (`tools/signal_sim/results_cal.md`). Over the part tolerances the simulated difference is
  1.04 to 6.32 ns (to 7.03 ns in Hi-Z mode), so the error of the constant is −2.42 to
  +2.86 ns (+3.58 ns in Hi-Z mode). It is not measured on a board.
- The measuring range (±6 cycles) applies to the detector value. At 300 MHz (±20 ns) a board
  with a slow new-die U19 and fast camera buffers has a detector value of 21.6 to 23.7 ns in
  the simulation, and the calibration stops with `out of range`. At 150 MHz all simulated
  cases are in the range.
- A fixed difference between pio0 and pio1 (see above) is in the measured value, as it must be.
- The offset has steps of one cycle. After the calibration, up to half a cycle stays (3.333 ns;
  1.667 ns at 300 MHz). The reply gives this remaining value.
- Accuracy of the fit with simulated detector data (`tools/extsync_cal_check`): the largest error
  of D is 0.06 ns at 150 MHz and 0.03 ns at 300 MHz. The data have these effects: an unknown
  gain and offset, ADC noise of up to 3 counts for each sample, an ADC bow of 3 counts, a dead
  zone or a rounded response of 3 ns, a rise/fall difference of ±1.5 ns and a pulse stretch of
  2 ns. This is the error of the calculation only. The real detector can have effects that the
  model does not have.
- The ADC: `adc_gpio_init(26)` at boot makes GP26 an analog pin (no pulls, digital input buffer
  off), because the pin is at an analog level all the time (RP2350-E9). `adc_init()` runs at
  each calibration. clk_adc is 48 MHz from pll_usb at both system clocks. The firmware selects
  only ADC0. GP29 (ADC3) is a pin of the radio on a Pico 2 W, and the firmware does not touch
  it. The radio driver does not use the ADC on an RP2350.
- "Not calibrated" is not a hardware fault: `:DIAG:HARD?` does not report it.
  `:OUTP:EXTS:STOR?` gives `1` if the flash holds an offset record and this is the offset in use.

### First-board detail of the calibration

The steps and the pass criteria are in
[check 4](../FIRST_BOARD_CHECKS.md#check-4-external-sync-out-j12) of the first-board checks. This is the
full text behind them, with the points that are still open.

- **Calibrate the J12-to-camera offset (the normal procedure for each board).** The board
  measures the offset itself with its phase detector (GP26). You do not need an oscilloscope
  for this step.
  1. Power the board with the 15 V charger on J17 (`12V OK` LED lit) and with the camera
     power on. Use the 150 MHz clock (clock jumper open). The board must be DISARMED.
  2. Send `:OUTP:EXTS:STOR?`. A board that was not calibrated gives `0`.
  3. Send `:OUTP:EXTS:CAL?`. The command takes approximately 0.2 s. During this time the
     camera trigger lines and J12 carry pulses at 2.3 MHz: disconnect a device that these
     pulses can disturb.
  4. Read the reply: `<code>,<measured>,<offset>,<remaining>`. Example:
     `0,1.070222900E-08,-1.333333333E-08,-2.631104000E-09` means that J12 was 10.702 ns
     later than the camera trigger, that the board set the offset to −13.333 ns (−2 steps),
     and that J12 is now 2.631 ns early. The code must be `0`, the measured value must be
     in the range that the simulation of the board gives, −10 ns to +31 ns
     ([External Sync Out](SIGNALS.md#external-sync-out-j12)), and the remaining value
     must be within half a step (±3.333 ns).
  5. Send `:SYST:ERR?`: it must give `0,"No error"`. Send `:OUTP:EXTS:STOR?`: it must give `1`.
  6. A code that is not `0` is an error. `:SYST:ERR?` gives the text;
     [COMMANDS.md](../COMMANDS.md#external-sync-out-calibration) and
     [Troubleshooting](../TROUBLESHOOTING.md#troubleshooting) give the cause. Error -241 with
     `no Sync Out pulse: 15 V supply missing?` means that the charger is not connected.
  7. Record the measured value, the offset, the remaining value and the settings of J21 and
     J22 in your notes for this board: the silkscreen has no field for them.
- **Repeat test (first board).** Send `:OUTP:EXTS:CAL?` ten times, also after ten
  `:OUTP ON` / `DISARM` cycles and after a power cycle. Record the spread of the measured
  value. The accuracy of the calibration is a design estimate until this test and the
  comparison below are done: `tools/extsync_cal_check` gives 0.06 ns for the calculation on
  simulated data, which says nothing about the real detector. The measured value also
  contains any fixed difference between the two PIO blocks (GP11 is on pio0, GP9 on pio1),
  which was not measured before.
- **Calibration without the charger (first board).** Unplug J17 (Pico on USB only) and send
  `:OUTP:EXTS:CAL?`: the code must be `-241`, `:SYST:ERR?` must give
  `-241,"Hardware missing;no Sync Out pulse: 15 V supply missing?"`, and `:OUTP:EXTS:OFFS?` must
  give the same value as before. Send `:OUTP ON`, then `:OUTP:EXTS:CAL?`: the code must be
  `-221`. Send `DISARM`.
- **Settings after a calibration (first board).** Set values that are not the defaults
  (for example `:FREQ 2 KHZ`, `:MARK:WIDT 5 US`, `:PIX:GATE ALW`), send `:OUTP:EXTS:CAL?`,
  and check that the queries give the set values. During the calibration, Laser 1 and Laser 2
  (J7, J8) must stay at 0 V (do this with J11 on 1-2). After it, the camera trigger lines and
  J12 must be at 0 V. Then open J11, send `:OUTP ON`, and check with the scope that the marker
  has the set period and width again.
- **Optional: compare with an oscilloscope (do this on the first board).** Send
  `:OUTP:EXTS:OFFS 0`. Measure J12 through the 50 Ω-terminated
  input, Trigger1 at J1 pin 4 with a 10× probe and a short ground spring, at the 50 % points of
  the rising edges (J12 ~2.4 V, Trigger1 0.9 V). Deskew the two scope channels first, and
  subtract the delay of J12's cable (RG-58 ~5.05 ns/m). Positive = J12 later. Measure the
  falling edges in the same way. Then send `:OUTP:EXTS:CAL?` and compare:
  - The measured value of the calibration is the mean for the rising and the falling edges,
    at the output of the buffer of line 6 and at the output of the J12 driver. The scope
    measures at the connectors. The firmware adds the board constant `kExtSyncCalBiasFs`
    (`src/board.h`, 3.46 ns from the simulation) for this difference. If the two results
    still differ by a constant value, record it, so that the constant can be corrected.
  - To set a value by hand, send `:SYST:ECHO ON`, then `:OUTP:EXTS:OFFS` with the scope value
    and the opposite sign, while DISARMED and at 150 MHz. Send the value with its decimals:
    the firmware rounds it one time, to the nearest step. Example: Sync Out measured 11.4 ns late
    → `:OUTP:EXTS:OFFS -11.4 NS` (1.71 steps) →
    `OK :OUTP:EXTS:OFFS -1.333333333E-08 (-13.333 ns, -2 cyc, stored)`. The step is 6.667 ns
    (3.333 ns at 300 MHz) and the range is ±8 cycles. Measure again: the rest must be within
    half a step (here 11.4 − 13.333 = −1.9 ns: J12 is now 1.9 ns early).
- Power-cycle and check that `:OUTP:EXTS:OFFS?` gives the set value, that `:OUTP:EXTS:STOR?`
  gives `1`, and that `*RST` does not
  change them. `:DIAG:HARD?` must give `"OK"` and `:SYST:ERR?` must give `0,"No error"`.
- **Flash sector of the offset (first board, Pico 2 W).** The offset and the Wi-Fi set-up are in
  different flash sectors. Store a Wi-Fi set-up (`:SYST:COMM:WLAN ON`), then set three
  different offsets, then power-cycle: the last offset and the Wi-Fi set-up must both be
  there (`:OUTP:EXTS:OFFS?`, `:SYST:COMM:WLAN:SSID?`, `:SYST:COMM:WLAN:SAV?` gives `1`). Store
  the Wi-Fi set-up again with another name and power-cycle: the offset must be the same.
  Then set an offset with the radio joined, and check that the link comes back
  (`:SYST:COMM:WLAN:LINK?`). These flash writes were checked only on a computer
  (`tools/cal_check`), not on a board.
- These values are for `+VCAM` = 1.8 V. With J22 fitted (3.3 V) the camera buffers are faster
  and the camera edge is about 2.6 ns earlier (typical; `tools/signal_sim/rev3_sim.py`). Calibrate
  again (`:OUTP:EXTS:CAL?`) after a change of J22 or J21.

## Pixel-reset gate (`:PIX:GATE`)

pio0 SM3 runs the same pulse program on GP16, with the pin's output inverted in the GPIO block
(`GPIO_OVERRIDE_INVERT`), so the program's pulse becomes the pixel reset. It pulls TDRSTN low
`PIXLAG` after the last laser pulse ends (CH1 rise + DELAY + WIDTH + PIXLAG) and releases it
`PIXLEAD` before the next CH1 rise, cycle-exact and locked to CH1 (checked in
`tools/timing_check/check_pixgate.py`). `:PIX:GATE ARMed` runs it only while the laser pins carry
pulses, `:PIX:GATE ALWays` always. This gate is the only source of the camera pixel reset: the board
has no pixel-reset input, so with `:PIX:GATE OFF` the pixels are never held in reset.

A stopped gate leaves its output latch LOW, which (inverted) leaves the pin HIGH, so DISARM, a
restart hold-off and a reset all leave the pixels free. Rules (checked only while the gate is `ARMed` or `ALWays`): PIXLEAD ≥ 13 cycles (86.667 ns; the
5 fixed low cycles of the program and the common lead of 8), and
PIXLEAD + DELAY + WIDTH + PIXLAG ≤ 1/FREQ − 3 cycles. The first pair after a start has no reset
before it. SYNC uses no state machine (it is the clock generator), and it is independent of the
laser timing.

## Timing: what you set is what you get

- **Every query returns the realized value,** e.g. `:PULS:DOUB:DEL 1003 NS`, then
  `:PULS:DOUB:DEL?` → `1.000000000E-06` (150 cycles); with the echo on, the setting itself replies
  `OK :PULS:DOUB:DEL 1.000000000E-06 (1000.000 ns, 150 cyc)`. The user never has to correct a
  setting for rounding or for fixed instruction overheads.
- **CH2 rises exactly DELAY after CH1,** to the nearest 6.667 ns cycle. This is exact in a
  cycle-accurate model of the PIO; see `tools/timing_check/`.
- **The camera trigger fires with every pulse pair** and is locked to CH1, as the marker and as
  the CH1 copy: it runs the same program at exactly
  the laser period in cycles, started on the same cycle, so it rises with every CH1 pulse and can't
  drift. Each camera timestamps the marker into its event stream, which gives every PIV pair its own
  reference time.
- **SYNC** is fixed at 1 MHz, generated by the RP2350 clock generator (clk_gpout1), whose 16.16
  divider takes clk_sys straight to the pin with 50 % duty correction. At the 150 MHz system clock
  the divider is exactly 150 (300 at 300 MHz), so SYNC is exact and jitter-free; pulse-setting
  changes do not affect it.

## Boot and arming

- **The firmware starts DISARMED.** An early start-up hook (`src/laser_gate.cpp`, `.preinit_array`
  priority 00110) drives GP12/GP13 LOW right after the chip's peripheral reset, before clock setup,
  USB, the Pico 2 W's radio-chip initialisation and `setup()`. They stay LOW until the host sends
  `:OUTP ON` (over USB, or over the network link if it is set up). The camera trigger and J12 stay LOW in the same way. SYNC starts in `setup()` and keeps running
  while DISARMED. A second hook (`src/clock_mode.cpp`, priority 00700, after the clock setup) reads
  the [clock jumper](#clock-jumper-j20-300-mhz-overclock); the laser pins are already LOW then.
- **`:OUTP ON`** (arming) starts CH1, CH2, the camera trigger and J12 together, so the first
  laser pulse is full width and in step. The command ends at once; the pulses begin after a **restart
  hold-off** of one pulse period (the longer of the old and new periods, ≤ 1 s), counted from when
  the laser pins last carried pulses. After a restart of the board, the pulses cannot start until 1 s
  after it. Changing pulse settings while armed goes through the same
  restart. The hold-off keeps the laser pulse spacing ≥ the set period under any sequence of
  commands, so a host looping `:OUTP ON` / `DISARM` can't fire faster than FREQ. The camera trigger and J12 pause
  during it, so cameras miss triggers in that time. `:OUTP:PEND?` gives the time left.
- **`DISARM` can never be refused and acts at once.** The six characters `DISARM` (any case)
  anywhere in the input disarm immediately (mid-line, inside an over-long line, after backspace
  edits) and cancel a pending start; nothing else on that line runs. This is not SCPI: it is a
  safety extension. `:OUTP OFF`, `:ABORt` and `*RST` also disarm, as ordinary commands. Lines may
  end with CR, LF or CRLF, so PuTTY, Tera Term, screen and minicom all work.
- **J7/J8 pulse only when all three are true:** firmware ARMED, J11 on 1-2 (hardware interlock), and
  `LASER_PWR_OK` (12 V rail in its window).
- **Watchdog.** A 3 s hardware watchdog, fed only from the main loop, restarts the chip if the
  firmware hangs. It comes back DISARMED, `:DIAG:RES:CAUS?` gives `WATCHDOG`, and
  `:DIAG:WATC:RES?` gives the count. The period is 8 s in place of 3 s while the radio chip of a
  Pico 2 W starts (at power-up if Wi-Fi is set up, and during `:SYST:COMM:WLAN ON`, `OFF` and
  `:SYST:COMM:WLAN:CLE`, which stop the command loop for that
  call); the lasers are DISARMED then. No other command is designed to hold the firmware; to test the watchdog, write `0x80000000` (TRIGGER) to
  `WATCHDOG_CTRL` (`0x400d8000`) over SWD with the core running (a halted core pauses the
  watchdog).
- **Replies never block the firmware.** Each reply line is written whole. A link's replies wait
  for a slow host only out of a 250 ms budget, which comes back at one eighth of the time that
  passes; once it is used up, replies stop waiting until the host catches up. While more input
  of the link waits behind a command (a DISARM could be in it), every wait is charged to the
  budget. While nothing waits behind it, a wait is charged only as far as the host reads slower
  than 20 kB/s, so a host that polls fast loses no line. So a slow host can
  delay a DISARM only for a limited time, and can't trip the watchdog. The main loop ends a link's turn
  after 5 ms, so another link costs one slow command for each turn, until its own budget is used up. The
  test values, and what they do not cover, are in
  [Two links and `DISARM`](NETWORK.md#two-links-and-disarm).
  Replies that couldn't be sent are dropped a whole line at a time, and their bytes are counted
  (`:DIAG:TXDR?`, for each link).
- **No greeting.** The firmware sends nothing that was not asked for. A problem of the pulse
  hardware at start goes into the error queue of the USB link as error -240
  (`:SYST:ERR?`; `:DIAG:HARD?` gives the same reason), and `*ESR?` gives the power-on bit (128).
  After a reset, `setup()` waits up to 1.5 s for the USB host.
- **Host scripts** must send `:OUTP ON` after every reset, and should send `:DIAG:RES:CAUS?` first
  (require an operator action after `WATCHDOG`). A setting gives no reply: read the error queue
  (`:SYST:ERR?`) after the settings.
- **Losing the USB link does not disarm.** The firmware doesn't watch the USB connection, and J17
  alone keeps the board powered, so a pulled cable, a sleeping PC or a killed host script leaves an
  ARMED board pulsing with no serial path for `DISARM`. The hardware stops are J11 (off 1-2) or
  unplugging J17.

**Remaining hazards the firmware can't remove.** Both need a reset to land during a laser pulse, so
the chance per reset is at most the duty.

- *A reset mid-pulse* (watchdog, or the 1200-baud restart that `pio run -t upload` uses) releases
  the pin instead of driving it LOW. R17/R18 and the pin's own pull-down then discharge it in an
  estimated 35–80 ns (scaled from 70–150 ns for the earlier 10 kΩ pull-downs), so that one pulse can end up to that much later than WIDTH. Measure it (scope
  GP13 while forcing a watchdog reset). If it matters, fit R17/R18 = 2.2 k (τ ≈ 30 ns; 1.5 mA while
  high, well within the GPIO's drive).
- *A debugger warm reset (SYSRESETREQ)* leaves the PIO running while the boot ROM latches the pins,
  so a pin caught HIGH can stay HIGH until the start-up hook runs: milliseconds. **Before any SWD
  session or debugger reset: DISARM and open J11 (or unplug J17).** The one deliberate exception is
  the watchdog test in [first-board check 1](../FIRST_BOARD_CHECKS.md#check-1-laser-outputs), done into a 50 Ω scope input with
  no laser driver connected.

## Clock jumper (J20): 300 MHz overclock

**J20** is a vertical 2-pin header right of the Pico's GPIO end, below the J14 row, with R29 just
right of it (silkscreen `CLOCK JUMPER`, `OPEN = 150 MHz`, `FIT = 300 MHz (OVERCLOCK)`). Pin 1
(square pad, the lower pin) is `CLK_SEL_JMP`, which reaches `CLK_SEL` = GP10 (J14 pad 14) through
**R29 (1 kΩ)**; pin 2 is GND.

- **R29 protects GP10.** Firmware older than the clock jumper (before commit 5dfedd5) drove GP10
  push-pull as the SYNC output, and any other program may drive it too. With the shunt fitted, R29
  limits that current to about 3.3 mA. The internal pull-up is tens of kΩ, so a fitted shunt still
  reads about 0.1 V, far below the 0.8 V LOW threshold.
- **No external pull-up and no capacitor on `CLK_SEL`.** The internal pull-up is enough for the
  short trace, and a capacitor would slow the rise so that an open jumper could read as fitted.
- On a bare Pico, a wire from GP10 (pin 14) to GND (pin 13) acts as a fitted shunt (add a 1 kΩ
  resistor in series for the same protection).

| Clock jumper (GP10 to GND) | clk_sys | Step | Shortest `WIDTH` / `MARKERWIDTH` |
|---|---|---|---|
| Open, no shunt (default, fail-safe) | 150 MHz, the RP2350's rated speed | 6.667 ns | 20.000 ns |
| Shunt fitted | 300 MHz, twice the rated speed | 3.333 ns | 10.000 ns |

- **Read once at boot**, by a start-up hook (`src/clock_mode.cpp`, `.preinit_array` priority 00700).
  It runs after the SDK's clock setup and before the Pico 2 W's radio-chip initialisation, USB and
  `setup()`, so everything after it sees the final clock. Moving the shunt has no effect until the
  next reset. GP10 has the internal pull-up, and the jumper pulls it to GND; a lost shunt gives the
  rated clock.
- **With the shunt fitted, the hook:**
  1. raises the core voltage from 1.10 V to 1.30 V (the highest the SDK allows without unlocking
     the limit) and waits 1 ms, as the SDK does after a voltage change;
  2. doubles the flash-interface (QMI) timing fields that count clk_sys cycles, so the flash keeps
     its 50 MHz clock, sample point and chip-select times (clock divider 3 → 6, sample delay 2 → 4
     half-cycles, deselect time 7 → 14 cycles; COOLDOWN, which only trades power for speed, stays).
     It writes them from RAM while the interface is idle;
  3. sets clk_sys to 300 MHz (pll_sys 1500 MHz / 5 / 1) through the SDK, which also moves clk_peri
     to 48 MHz (UART and SPI are unused);
  4. stops the unused HSTX clock, which would otherwise follow clk_sys to 300 MHz.

  USB, the timer and the watchdog run from their own clocks and do not change.
- **Everything timed follows the clock.** All settings realize in 3.333 ns steps, the SYNC divider is
  exactly 300 (SYNC stays an exact 1 MHz), and every query returns the realized values.
  `:DIAG:CLOC?` gives `300000000`, `:DIAG:CLOC:MODE?` gives `"OVERCLOCK (jumper fitted)"` and
  `:DIAG:VREG?` gives `1.300000000E+00`. `tools/timing_check` runs every clock-dependent check at
  300 MHz too.
- **No overclock after a watchdog restart.** If the watchdog has fired since the last power-up or
  RUN reset (`:DIAG:WATC:RES?` > 0), the hook keeps 150 MHz with the shunt fitted, and
  `:DIAG:CLOC:MODE?` gives `"STANDARD (jumper fitted, overclock off: watchdog reset since power-up;
  power-cycle to retry)"`. An unstable chip therefore can't crash in a loop at 300 MHz. To try 300 MHz again,
  power-cycle both J17 and the Pico's USB.
- **Back to 1.10 V at 150 MHz.** The voltage regulator keeps its setting through a watchdog or soft
  reset, so on every start that stays at 150 MHz the hook sets the default 1.10 V again
  (`:DIAG:VREG?` gives `1.100000000E+00`).
- **300 MHz is outside the RP2350's specification.** Each chip is different, and the higher voltage
  makes the chip hotter. Once running, the watchdog catches a hang (the chip restarts DISARMED, then
  at 150 MHz). It starts only at the end of `setup()`, about 1.5 s after a reset: a chip that hangs
  before then shows no serial port and stays hung. Then remove the shunt and power-cycle. The laser
  pins are LOW from the first start-up hook on, so they stay LOW. Nothing detects a chip that keeps
  running and makes wrong timing. J11 and the 12 V power-good gate stay the hardware stops.

**Before you rely on 300 MHz with a given Pico** (again for every replacement Pico):

1. Fit the heat sink on the RP2350. Fit the shunt, power-cycle, and check that
   `:DIAG:CLOC?;CLOC:MODE?` gives `300000000;"OVERCLOCK (jumper fitted)"`.
2. With J11 open (lasers off) and the outputs into 50 Ω scope inputs, repeat the timing points of
   [first-board check 1](../FIRST_BOARD_CHECKS.md#check-1-laser-outputs) at the finer step, e.g.
   `:PULS:DOUB:DEL 13 NS` → 13.333 ns and `:PULS:WIDT 10 NS` → 10.000 ns.
3. Soak test: run at the highest frequency and the shortest settings you will use, in the enclosure, at
   the highest room temperature you expect, for several hours (overnight is better). Use the scope's
   pulse-width trigger to catch any pulse of the wrong width. Then `:DIAG:WATC:RES?` must give `0`
   and `:DIAG:HARD?` must give `"OK"`.
4. Optional: to make less heat, lower the voltage (`kOverclockVreg` in `src/clock_mode.cpp`) to the
   lowest value that still passes step 3 with margin. `:DIAG:VREG?` gives the setting.
