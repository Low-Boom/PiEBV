# J12 self-calibration check

Host check of the J12 self-calibration of the firmware (`src/extsync_cal.h`, command
`:OUTP:EXTS:CAL`). It compiles the same header as the firmware. It needs no board.

| File | What it does |
|---|---|
| `phase_model.h` | A model of the phase detector of the Rev 3 board: the ADC value on GP26 for an offset of n cycles. It is also used by the [simulator](../piebv_sim). |
| `extsync_cal_check.cpp` | The checks (see below). |

## Running

Any C++17 compiler works (g++, clang++, MSVC or zig):

```
cd tools/extsync_cal_check
g++ -std=c++17 -O2 -Wall -Wextra -o extsync_cal_check extsync_cal_check.cpp      # .exe on Windows
./extsync_cal_check
```

No C++ compiler? In an activated Python environment, `uv pip install ziglang`, then write
`python -m ziglang c++` in place of `g++`. On Windows, give the output file the ending
`.exe`.

Expected output:

```
measurement set: period 64, width 24 cycles, offsets -8..+8 realize at 150 and 300 MHz
sweep: 54792 cases Ok, 8712 outside the measuring range; tolerance 0.300 ns
worst |error| of D: 0.060 ns at 150 MHz, 0.026 ns at 300 MHz
board constant kExtSyncCalBiasFs = 3460000 fs
extsync_cal_check: all checks passed
```

A failed check prints its line, and the exit code is 1. Run it after any change to
`src/extsync_cal.h` or `src/pulse_timing.h`.

## What it checks

1. **The measurement set.** For each offset from −8 to +8 cycles, at 150 MHz and at 300 MHz,
   the pulse set of the calibration passes `realizeTiming()` with a period of 64 cycles and a
   trigger width of 24 cycles. The words for CH1, CH2, the trigger and External Sync Out fit
   the pulse program, the duty of J12 is below 50 %, and the pixel-reset gate does not run.
2. **Exact data.** For an ideal V shape the fit returns the lowest point to 1e-9 cycle.
3. **Realistic data.** 63504 cases: D (J12 minus the camera trigger at offset 0) from −12 ns to
   +32 ns in steps of 0.1 ns, at both clocks, with all combinations of these effects:
   - +VCAM 1.8 V or 3.3 V, a gain error of ±10 %, a low level of 5 to 125 mV, an ADC offset of
     −8 to +12 counts, and an ADC bow of ±3 counts;
   - ADC noise of 0.5 or 3 counts (rms) on each of the 512 samples, and the rounding to whole
     counts;
   - no dead zone, a rounded response below 3 ns, or a hard dead zone of 3 ns (the gate gives
     no pulse below 3 ns);
   - a difference between the rising and the falling edge of −1.5, 0 or +1.5 ns;
   - a constant stretch of each XOR pulse of 0 or 2 ns.

   Inside the measuring range (|D| ≤ 6 cycles: 40 ns at 150 MHz, 20 ns at 300 MHz) the fit
   must give D within **0.3 ns**. Outside it the fit must say "too late" or "too early" with the
   correct sign (or give a correct value, immediately outside the range). **The largest error
   is 0.060 ns at 150 MHz and 0.026 ns at 300 MHz.**
4. **Data that the fit must refuse**, each with its error: no Sync Out pulse (flat, also with noise
   of 3 counts), no detector signal, a flat line with strong noise, random data, one arm only
   (D at 9, 12 and 15 cycles, both signs), an ADC at its limit, an inverted V, two arms with
   different slopes, a bent arm, a slope that is too small, and a value that is not a number.

## What it does not check

- **The model is from the design of the board, not from a measurement.** The real detector can
  have effects that the model does not have. The 0.06 ns is the error of the calculation with
  this model. It is not the accuracy of the calibration on a board.
- D in the model is the mean of the offsets of the rising and the falling edges. This is the
  value that the detector can measure. If the two edges have different delays, the offset of
  the rising edge is different by half of the difference.
- The detector measures on the board (buffer output and driver output). The connectors and the
  cables are not in the model. The board constant `kExtSyncCalBiasFs` (`src/board.h`) corrects
  the fixed part; its value (3.46 ns) is from the simulation of the board, not from a measurement.
- The sequence in `src/main.cpp` (the PIO loads, the ADC, the times) is not in this check. The
  simulator runs the protocol part ([`scpi_check.py`](../piebv_sim/README.md)); the rest is in
  check 4 of the [first-board checks](../../docs/FIRST_BOARD_CHECKS.md#check-4-external-sync-out-j12).
