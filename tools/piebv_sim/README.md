# PiEBV simulator

The firmware's command protocol, running on your computer. `piebv_sim` compiles the unmodified
`src/protocol.cpp` and `src/pulse_timing.h` against a small fake of the Arduino core (`fake/`). It
reads serial bytes on stdin and writes the board's replies on stdout. Every reply, error and
realized value is the one the board would give (the simulator is the USB link).

It exists so the [web GUI](../piebv_gui) and host scripts can be developed and tried without a board:
`python tools/piebv_gui/piebv_gui.py --connect sim`.

## Building

Any C++17 compiler works (g++, clang++, MSVC or zig). From this directory:

```
g++ -std=c++17 -O2 -I fake -I ../../src -o piebv_sim piebv_sim.cpp ../../src/protocol.cpp
```

- On Windows, name the output `piebv_sim.exe`.
- No C++ compiler? In an activated Python environment, `uv pip install ziglang`, then write
  `python -m ziglang c++` in place of `g++`.
- With MSVC: `cl /std:c++17 /EHsc /I fake /I ..\..\src piebv_sim.cpp ..\..\src\protocol.cpp`.
- Rebuild after any change to `src/protocol.cpp`, `src/protocol.h`, `src/pulse_timing.h`,
  `src/extsync_cal.h`, `src/board.h`, `src/wifi_config.h` or
  `../extsync_cal_check/phase_model.h`.
- The binary is not tracked in git.

You can also run it on its own and type commands. It sends nothing until you send a command. A
setting gives no reply; send `:SYST:ECHO ON` to get one:

```
./piebv_sim
*IDN?
:SYST:ECHO ON
:PULS:DOUB:DEL 12 US
:FREQ?;:PULS:WIDT?;DOUB:DEL?
```

Or send the commands through a pipe:

```
printf ':PULS:DOUB:DEL 1003 NS\n:PULS:DOUB:DEL?\n' | ./piebv_sim
```

`./piebv_sim --overclock` simulates a board with the clock jumper fitted: clk_sys 300 MHz (3.333 ns
steps), and `:DIAG:CLOC:MODE?` gives `"OVERCLOCK (jumper fitted)"`.

Options for the J12 self-calibration (`:OUTP:EXTS:CAL?`):

| Option | Effect |
|---|---|
| `--j12-delay <ns>` | The time from the camera trigger to J12 at offset 0 on the simulated board, at the connectors. Default 10.7. The value can be negative. The simulated detector gets this value minus the board constant `kExtSyncCalBiasFs` (3.46 ns), and the firmware adds the constant again. If the detector value is outside ±40 ns (±20 ns with `--overclock`), the command gives the error `out of range`. |
| `--no-12v` | The simulated board has no 15 V supply: J12 does not pulse, and the calibration gives error -241 (`no Sync Out pulse: 15 V supply missing?`). |

```
printf ':OUTP:EXTS:CAL?\n:SYST:ERR?\n' | ./piebv_sim --j12-delay -8.2
```

## SCPI check (`scpi_check.py`)

`scpi_check.py` checks the SCPI protocol of the firmware in the simulator. It sends program
messages to a new simulator for each check and compares the replies with the expected texts:

- `*IDN?`, the other common commands and the status registers (`*ESR?`, `*ESE`, `*SRE`, `*STB?`,
  `*CLS`, `*RST`);
- no greeting, and no reply to a setting;
- the realized values in NR3 form, the suffixes, `DEFault`, and the steps at 150 MHz and 300 MHz;
- long and short headers, lower case, optional words and the current path;
- arming, the hold-off, `:ABORt`, and `DISARM` anywhere in the input;
- the camera trigger source (`:OUTP:TRIG:SOUR`) and the External Sync Out offset
  (`:OUTP:EXTS:OFFS`): the values, the ±8 step range at 150 MHz and 300 MHz, `*RST`, and the
  refusal while armed;
- the one rounding of the offset to the nearest step: values with decimals (`-56.6 NS` gives
  −8 steps at 150 MHz, `1.6 NS` gives 0 at 300 MHz), the ties (a tie goes away from 0) and the
  ±8.5 step limits at both clocks;
- the J12 self-calibration (`:OUTP:EXTS:CAL`, `:OUTP:EXTS:STOR?`) with the simulated phase
  detector: the reply and the measured value for eight delays at both clocks, the offset that it
  sets, the echo, the refusal while armed and while a start is pending, the settings after a
  calibration, the errors for no 15 V supply and for a delay that is out of range, and a new
  offset that does not fit with the settings;
- the 13-step limits of the pulse program for DELAY, WIDTH, MARKERWIDTH and PIXLEAD;
- the error queue: the order, the overflow, each error number, and which errors end the rest of a
  line;
- the echo switch (`:SYST:ECHO`);
- the Wi-Fi set-up (`:SYST:COMM:WLAN`) as on the USB port, and the network queries;
- the diagnostics queries, and the length of the `:SYST:HELP:HEAD?` block.

Build the simulator first (see above), then, from this directory:

```
python scpi_check.py                 # or: python scpi_check.py <path to piebv_sim>
```

It prints `scpi_check: all checks passed`. A failed check prints its name, the reply and the
expected reply, and the exit code is 1. Run it after any change to `src/protocol.*`,
`src/pulse_timing.h`, `src/extsync_cal.h` or `src/wifi_config.h`.

## What it does and does not do

| Simulated | Not simulated |
|---|---|
| Every command, reply and error, and the order-dependent accept/reject rules | Anything timed: no PIO, no pulses, no sync clock |
| Arming, with the real start hold-off: `:OUTP:PEND?` counts it down, and the echo of `:OUTP ON` gives it | The J11 interlock, the 12 V laser-rail gate and the hardware check; `:DIAG:HARD?` always gives `"OK"` |
| The realized cycles and values from `pulse_timing.h` | The reset reason and the watchdog registers (`:DIAG:RES:CAUS?` always gives `POWER_ON`), which are placeholders |
| The Wi-Fi settings (`:SYST:COMM:WLAN`) as on the USB port of the board, with their checks and errors | The radio, the network link and the flash: `:SYST:COMM:WLAN ON` shows a joined network with a made-up address at once, and nothing is stored (error 101 and `:SYST:COMM:WLAN:SAV?` = 0 after a change) |
| The camera trigger source (`:OUTP:TRIG:SOUR`) and the External Sync Out offset (`:OUTP:EXTS:OFFS`), with their limits and the refusal while armed | The flash sector of the offset (`src/cal_store.*`; its record logic has the host check [`tools/cal_check`](../cal_check)). In the simulator the offset is 0 at each start, and **each** accepted `:OUTP:EXTS:OFFS` is in use but not stored: it always leaves the warning `101,"Set-up not stored;simulator: nothing is stored"` in the error queue. On a board, an offset that is stored leaves no entry. |
| The J12 self-calibration (`:OUTP:EXTS:CAL`): the real sweep, fit, checks and reply (`src/extsync_cal.h`), with the refusal while armed | The phase detector, the ADC and the pulses. A model ([`phase_model.h`](../extsync_cal_check/phase_model.h)) gives the ADC values: a V shape for the delay of `--j12-delay`, with noise and a rounded response near 0. The model is from the design, not from a board. Nothing is timed: the 0.2 s of the calibration pass at once (only `:DIAG:UPT?` moves). `:OUTP:EXTS:STOR?` always gives `0`. |
| One link: stdin and stdout are the USB link | The network link (see [`tools/net_check`](../net_check)) |

`piebv_sim.cpp` emulates the hooks that `src/main.cpp` installs, with the hardware calls removed:
- arming;
- the restart hold-off;
- applying a parameter set;
- setting the External Sync Out offset (refused while armed; nothing is stored);
- the J12 self-calibration (`calibrateExtSync()` and `CalBench`): the same sequence, with the
  model in place of the PIO and the ADC. The simulator records which pulse set is loaded. If
  the set of the user is not loaded again after a calibration, `:DIAG:HARD?` gives
  `simulator: the pulse train in use is not loaded` (`scpi_check.py` checks this);
- the read-outs for `*IDN?` and the `:DIAG` queries;
- the Wi-Fi set-up (`net::netInfo()` in `src/net_link.cpp` is the model for the `:SYST:COMM:WLAN`
  queries).

**When you change those hooks in `main.cpp`, mirror the change here.** The restart decision
(`pulseLoadDiffers()`) and the hold-off time (`restartHoldUs()`) come from `pulse_timing.h`, which
both use, so those two cannot drift apart. The cycle-exact behaviour
of the pulse program is covered separately by [`tools/timing_check`](../timing_check).
