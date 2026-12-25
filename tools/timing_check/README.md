# Timing check for `src/pulse_timing.h`

Host-side verification that the firmware's timing math produces exactly the
waveforms it reports. Run it after any change to `src/pulse_timing.h`.

The checks do **not** read `src/pio_pulse.cpp`: `pio_model.py` carries its own copy of
the pulse program (`PROG`, `WRAP_T`, `WRAP`). If you change the PIO program or its wrap,
mirror the change there first, or the checks will keep testing the old program.

| File | What it does |
|---|---|
| `harness.cpp` | Compiles the real `../../src/pulse_timing.h`. Reads `clk freq width delay markerwidth [combine [pixgate pixlead pixlag [trigsource extsyncoffset]]]` lines (times in ns; `extsyncoffset` in fs, signed, the unit of `PulseParams::extSyncOffsetFs`) and prints the realized cycles, formatted values, the FIFO words the firmware loads for all five channels (`pulseOutputCycles()`, with the common lead of 8 cycles) and which channels run while DISARMED and while ARMED (`pulseOutputRuns()`). The field list is at the top of the file. |
| `pio_model.py` | Independent cycle-level model of the RP2350 PIO running a copy of the pulse program (JMP X-- semantics, blocking PULL, wrap, SET timing — RP2350 datasheet ch. 11). `LEAD` is its copy of the common lead (`kExtSyncLeadCycles`). The model has one clock for all state machines: it takes the start of pio0 and pio1 on the same cycle as given. |
| `check_exhaustive.py` | The pulse program alone, without the common lead: every small configuration (period 8–47 cycles, all widths/delays): the loaded words give CH2−CH1 = DELAY, exact widths and periods from the first period on. |
| `check_random.py` | 3,600 random parameter sets at nine clock rates through the harness: every accept/reject decision matches an exact-rational model, every accepted set is cycle-exact in the PIO model, and every formatted ns/Hz string is correctly rounded. |
| `check_marker_lock.py` | MARKER fires with every pulse pair: it rises on the same cycle as every CH1 pulse, with its own width, for frequencies whose period is not a whole number of cycles; and the two fit boundaries, 2 × MARKERWIDTH ≤ 1/FREQ (50 % duty) and MARKERWIDTH ≤ 1/FREQ − 13 cycles. |
| `check_sync.py` | Confirms SYNC stays fixed at 1 MHz and checks its clock-generator divider (16.16, exactly 150 at 150 MHz and 300 at 300 MHz) and the frequency it realizes across system clocks. |
| `check_combined.py` | Combined mode (`:OUTP:COMB ON`, `COMBINE` in `pulse_timing.h`): every accept/reject decision against an exact model of the combined rules (DELAY ≥ WIDTH + 1 cycle and DELAY ≤ 1/FREQ − 2 × WIDTH), and CH1 + CH2 running the dual-pin program on the shared PIO pin latch give both laser pins the same double pulse, DELAY apart, cycle-exact. |
| `check_pixgate.py` | Pixel-reset gate on (`:PIX:GATE ARMed` or `ALWays`, `PIXGATE` 1 or 2 in `pulse_timing.h`): every accept/reject decision against an exact model of the gate rules (PIXLEAD >= 13 cycles, PIXLEAD + DELAY + WIDTH + PIXLAG + 3 cycles <= 1/FREQ), and CH1, CH2 and the gate state machine enabled together in the PIO model: every period the (inverted) gate asserts the pixel reset exactly PIXLAG after the last laser pulse and releases it exactly PIXLEAD before the next CH1, with no reset before the first pair. |
| `check_extsync.py` | Camera trigger source and External Sync Out (`:OUTP:TRIG:SOUR`, `:OUTP:EXTS:OFFS`; `TRIGSOURCE` and `EXTSYNCOFFSET` in `pulse_timing.h`): every accept/reject decision against an exact model, for both sources and signed offsets in fs (also 1 or 2 fs from the ±8.5 cycle limit and from a tie, and the 64-bit limits); CH1, the trigger and External Sync Out in the PIO model: the trigger rises with CH1 and is MARKERWIDTH (marker) or WIDTH (CH1 copy) wide, External Sync Out has the same width and rises exactly the realized offset later or earlier; J12's duty ≤ 50 % in both modes; for both sources the trigger and External Sync Out are off while DISARMED and run while ARMED; and the boundaries: the ±8.5 cycle limit at 150 and 300 MHz to 1 fs; one rounding to the nearest cycle, a tie away from 0 (10, 30, 50 ns at 150 MHz; 5, 15, 25 ns at 300 MHz), `-56.6 ns` at 150 MHz → −8 cycles and `1.6 ns` at 300 MHz → 0; a positive offset against the largest width. |

## Running

Any C++17 host compiler works (g++, clang++, MSVC, or zig):

```
cd tools/timing_check
g++ -std=c++17 -O2 -Wall -Wextra -o harness harness.cpp      # harness.exe on Windows
python check_exhaustive.py
python check_random.py
python check_marker_lock.py
python check_sync.py
python check_combined.py
python check_pixgate.py
python check_extsync.py
```

No C++ compiler? In an activated Python environment, `uv pip install ziglang`, then write
`python -m ziglang c++` in place of `g++` and leave out `-fsanitize=…`. On Windows, give the output file the ending
`.exe`.

**Read the output.** Each script exits nonzero when it prints mismatches or a boundary failure. A successful run
exits 0; each result line still ends in `mismatches 0` (or `bad 0`, `bad = 0`) and each `boundary` line in `ok`.

Set `PIDG_HARNESS` to use a harness binary somewhere else. On Windows, give a native path
(`C:\...\harness.exe`): an MSYS-style path (`/c/...`) fails with `WinError 2`. Expected key lines:

| Script | Look for |
|---|---|
| `check_exhaustive.py` | `fixed exhaustive P=8..47: 11480 configs, bad = 0`. (The last line, `current math CH2-CH1 error by D …`, shows the error of an earlier formula, for comparison. It is not a failure.) |
| `check_random.py` | `accepted 1158 rejected 2442 simulated 1158 mismatches 0` |
| `check_marker_lock.py` | `marker rises with every CH1 and CH2-CH1 = DELAY for 168 configs; 0 rejected ...`, then `boundary 2 x MARKERWIDTH <= 1/FREQ: ok` and `boundary MARKERWIDTH <= 1/FREQ - 13 cycles: ok` |
| `check_sync.py` | `fixed 1 MHz sync clock rates 6 bad 0` |
| `check_combined.py` | `combined: accepted 758 rejected 1042 simulated 758 mismatches 0`, then `boundary DELAY=WIDTH merges, DELAY=WIDTH+1 cycle separates: ok` |
| `check_pixgate.py` | `pixgate: accepted 814 rejected 1186 gated 429 simulated 429 mismatches 0`, then `boundary PIXLEAD >= 13 cycles, reset >= 3 cycles: ok` |
| `check_extsync.py` | `extsync: accepted 826 rejected 4174 simulated 826 (marker 299, CH1 copy 527) mismatches 0`, then four `boundary …: ok` lines |

Every script that takes a clock rate (all but `check_exhaustive.py`, which works in cycles) includes
300 MHz, the clock with the clock jumper fitted (`src/clock_mode.h`).

The flash record of the External Sync Out offset (`src/cal_store.h`) has its own host check,
[`tools/cal_check`](../cal_check): `g++ -std=c++17 -O2 -Wall -Wextra -o cal_check cal_check.cpp`,
then `./cal_check` (expected: `cal_check: all checks passed`). See
[docs/FIRMWARE_BUILD.md](../../docs/FIRMWARE_BUILD.md#calibration-store-check).

The J12 self-calibration (`src/extsync_cal.h`) has its own host check,
[`tools/extsync_cal_check`](../extsync_cal_check): it also checks that the pulse set of the
calibration passes `realizeTiming()` for each offset at 150 MHz and 300 MHz.

These checks cover the arithmetic and the program's cycle behaviour. They do not cover
`src/main.cpp` and `src/pio_pulse.cpp` (which state machines are started and stopped, and
the one-write start of pio0 and pio1), and they do not
replace a scope check on the board (see the [first-board checks](../../docs/FIRST_BOARD_CHECKS.md)).
