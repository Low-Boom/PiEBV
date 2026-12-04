# Building from source

This page tells you how to build the firmware and how to run the timing checks, the protocol
check, the calibration store check, the network check and the signal simulation. This page is part of the PiEBV documentation. The overview and the list of all pages are
in the [README](../README.md).

The firmware is Arduino C++ on the [arduino-pico](https://github.com/earlephilhower/arduino-pico)
core, built with [PlatformIO](https://platformio.org/) (the VS Code "PlatformIO IDE" extension, or
`python -m pip install platformio`). The exact versions of the platform, core and compiler are
fixed in `platformio.ini`.

| Command | Builds |
|---|---|
| `pio run` | `pico2w` (default): Raspberry Pi Pico 2 W |
| `pio run -e pico2` | plain Raspberry Pi Pico 2 (same pins and socket; no network link) |
| `pio run -t upload` | builds and uploads to a connected board (send `DISARM` first) |

Output files land in `.pio/build/<env>/`, including `firmware.uf2` for drag-and-drop loading. Load
the image that matches the fitted module. The first build takes longer because PlatformIO downloads
the platform and compiler.

**Flash layout.** `board_build.filesystem_size = 4096` in `platformio.ini` reserves one flash
sector at `0x103FE000` for the External Sync Out offset (`src/cal_store.h`). The sector is
between the image and the core's EEPROM sector at `0x103FF000`, which holds the Wi-Fi set-up. The
build log shows it: `Maximium Sketch size: 4186112 EEPROM start: 0x103ff000 Filesystem start:
0x103fe000 Filesystem end: 0x103ff000`. Do not change the value: the firmware checks the layout
at each start and does not store the offset if it is different. Do not use `pio run -t uploadfs`:
it writes over the sector. See
[Calibration sector](design/FIRMWARE_HW.md#calibration-sector).

**Pin map** (`src/board.h`): GP13 = CH1 → J7, GP12 = CH2 → J8, GP11 = camera trigger (the marker,
or a copy of the CH1 pulse) → cameras, GP9 = External Sync Out → J12 (board Rev 3),
GP15 = sync → cameras and TP3, GP16 = pixel-reset gate. The laser, trigger, External Sync Out and
gate outputs are driven by the RP2350's PIO (a small block of timing hardware beside the processor), and the sync
clock by its clock generator, so none of the timing depends on the software.

## Timing checks

`tools/timing_check/` checks the timing arithmetic in `src/pulse_timing.h`, step by step, against an
independent model of the PIO hardware. Run it after changing `pulse_timing.h`:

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

The expected output is listed in [its README](../tools/timing_check/README.md). These checks don't
replace a scope check on the board.

## Protocol check (simulator)

`tools/piebv_sim/` builds the firmware's command protocol (`src/protocol.cpp`) for a computer.
`tools/piebv_sim/scpi_check.py` sends SCPI commands to it and compares each reply with the
expected text: the common commands, the settings and the realized values, the header rules, the
error queue, the echo switch, the Wi-Fi set-up and the J12 self-calibration (with a simulated
phase detector). Run it after changing `src/protocol.*`, `src/pulse_timing.h`,
`src/extsync_cal.h` or `src/wifi_config.h`:

```
cd tools/piebv_sim
g++ -std=c++17 -O2 -I fake -I ../../src -o piebv_sim piebv_sim.cpp ../../src/protocol.cpp
python scpi_check.py
```

It prints `scpi_check: all checks passed`. A failed check prints its name, the reply and the
expected reply, and the exit code is 1. See [its README](../tools/piebv_sim/README.md).

## Calibration store check

`tools/cal_check/` checks the flash record of the External Sync Out offset (`src/cal_store.h`) on
a computer, with a model of a flash sector (an erase sets all bits, a write can only clear
bits). It checks the record encode and decode, an erased sector, one record, many records, a
full sector (one erase for each 256 writes), a write that the power cut at each byte, single-bit
errors in each position of the sector, and the page image of a write. Run it after changing
`src/cal_store.h` or the write sequence in `src/cal_store.cpp`:

```
cd tools/cal_check
g++ -std=c++17 -O2 -Wall -Wextra -o cal_check cal_check.cpp      # cal_check.exe on Windows
./cal_check
```

It prints `cal_check: all checks passed`. A failed check prints its line, and the exit code is 1.
The check does not cover `src/cal_store.cpp` (the flash calls and the layout check at start): see
check 4 of the [first-board checks](FIRST_BOARD_CHECKS.md#first-board-checks).

## J12 self-calibration check

`tools/extsync_cal_check/` checks the J12 self-calibration (`src/extsync_cal.h`) on a computer.
It has two parts. First, the pulse set of the measurement: it must realize for each offset from
−8 to +8 cycles at 150 MHz and at 300 MHz. Second, the fit: `phase_model.h` makes the ADC values
that the phase detector is expected to give, and the check compares the result of the fit with
the delay that the model had. Run it after changing `src/extsync_cal.h` or `src/pulse_timing.h`:

```
cd tools/extsync_cal_check
g++ -std=c++17 -O2 -Wall -Wextra -o extsync_cal_check extsync_cal_check.cpp      # .exe on Windows
./extsync_cal_check
```

It prints the largest error of the fit and `extsync_cal_check: all checks passed`. A failed check
prints its line, and the exit code is 1. The check does not cover the hardware: the phase
detector, the ADC and the sequence in `src/main.cpp`. See
[its README](../tools/extsync_cal_check/README.md) and check 4 of the
[first-board checks](FIRST_BOARD_CHECKS.md#first-board-checks).

## Network check

`tools/net_check/` runs the firmware's TCP link (`src/tcp_link.cpp`) and command protocol on a
computer, against a model of lwIP. It checks what happens to commands and replies when a host
closes or resets the connection, when a second host connects and when lwIP has no memory. Run it
after changing `src/tcp_link.*` or `src/protocol.*`:

```
cd tools/net_check
g++ -std=c++17 -O1 -g -Wall -Wextra -fsanitize=address,undefined -DPIEBV_NET_CHECK \
    -I fake -I ../piebv_sim/fake -I ../../src -o net_check \
    net_check.cpp ../../src/tcp_link.cpp ../../src/protocol.cpp
./net_check
```

It prints `net_check: all checks passed`. A second check, `tools/net_check/lwip`, runs the same
code against lwIP itself (the lwIP sources that PlatformIO installed for the firmware):

```
cd tools/net_check/lwip
sh build.sh
./lwip_check
```

Its last line is `lwip_check: all checks passed`. The two checks do not replace the
[network checks](FIRST_BOARD_CHECKS.md#network-checks) on a board: see [their README](../tools/net_check/README.md).

## Signal simulation

`tools/signal_sim/` is a transmission-line simulation of the trigger, laser and External Sync Out
nets, built from the routed board and datasheet values, run through the ngspice in KiCad 10.
`signal_sim.py` models the Rev 2 board, which has the trigger jumper J10: it gives the
CH1-to-CH2 skew for each J10 setting, J12's delay and its offset to the camera triggers,
and the output levels. `rev3_sim.py` does the trigger, laser and External Sync Out cases for the
Rev 3 board (no J10; J12 on GP9). `rev2_sim.py` adds the Rev 2 cases: the camera lines at 1.8 V and 3.3 V, the
camera cable with IDS and EVK4 inputs and the on-board 47 Ω series resistors, the supply budget of the camera buffers, the activity-LED
sense dividers and the gaps between the power islands. Run them after changing the routing or a
part in these chains; see [its README](../tools/signal_sim/README.md). It runs with KiCad's ngspice
on Windows and with libngspice on Linux.
