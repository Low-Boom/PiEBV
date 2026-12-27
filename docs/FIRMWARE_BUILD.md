# Building from source

This page tells a developer how to build the firmware and how to run the checks. To load a finished
image on a board, see [Setup](SETUP.md). The list of all pages is in the [README](../README.md).

**Contents:** [Build the firmware](#build-the-firmware) · [C++ compiler for the checks](#c-compiler-for-the-checks) ·
[Which check to run](#which-check-to-run) · [Timing checks](#timing-checks) ·
[Protocol check (simulator)](#protocol-check-simulator) · [Calibration store check](#calibration-store-check) ·
[J12 self-calibration check](#j12-self-calibration-check) · [Network check](#network-check) ·
[Signal simulation](#signal-simulation) · [Source files and tools](#source-files-and-tools)

## Build the firmware

The firmware is Arduino C++ on the [arduino-pico](https://github.com/earlephilhower/arduino-pico) core,
built with [PlatformIO](https://platformio.org/) (the VS Code extension "PlatformIO IDE", or
`python -m pip install platformio`). `platformio.ini` fixes the versions of the platform, the core and the
compiler. In the root folder of the repository:

```
pio run
```

Expected result: the lines `PiEBV control page: <n> bytes` and `pico2w ... SUCCESS`, and the image
`.pio/build/pico2w/firmware.uf2`. The first build takes longer, because PlatformIO downloads the platform and
the compiler.

| Command | Builds |
|---|---|
| `pio run` | `pico2w` (default): Raspberry Pi Pico 2 W |
| `pio run -e pico2` | plain Raspberry Pi Pico 2 (same pins and socket; no network link) |
| `pio run -t upload` | builds and uploads to a connected board (send `DISARM` first) |

- **Load the image that matches the fitted module.** `firmware.uf2` in `.pio/build/<env>/` is for
  drag-and-drop loading.
- **Built images in the repository.** `firmware/piebv_pico2w.uf2` and `firmware/piebv_pico2.uf2` are for
  users who do not build. After a change of the firmware or of the control page, commit the change, build
  both (`pio run -e pico2w -e pico2`) with no uncommitted change, copy each `firmware.uf2` to `firmware/`
  and commit the two files. `*IDN?` of these images then shows the commit that they were built from.
- **Control page.** `tools/web_page.py` packs the page of `tools/web_static` into the firmware in each
  build. There is no extra step: change the page, then build.
- **Version.** `tools/firmware_version.py` puts the git version into the reply of `*IDN?`. The version ends in
  `-dirty` if a tracked file has a change that is not committed.
- **Do not use `pio run -t uploadfs`.** It writes over the flash sector that holds the calibration of
  External Sync Out.
- **Do not change `board_build.filesystem_size = 4096`** in `platformio.ini`. It reserves that sector. The firmware
  checks the flash layout at each start and does not store the offset if the layout is different. The addresses
  and the reasons are in [Calibration sector](design/FIRMWARE_HW.md#calibration-sector).
- **Pins.** They are in `src/board.h`: see the [pin map](design/FIRMWARE_HW.md#firmware-pin-map).

## C++ compiler for the checks

The checks run on your computer and need no board. They need Python 3 and a C++17 compiler. The commands on this
page use `g++`. `clang++` takes the same options.

If no C++ compiler is installed, use zig, which installs as a Python package. In an activated Python environment:

```
uv pip install ziglang
python -m ziglang c++ --version
```

Then write `python -m ziglang c++` in place of `g++` in each command below, and leave out `-fsanitize=…`.
On Windows, give the output file the ending `.exe` (for example `-o harness.exe`). All checks on this page
passed with ziglang 0.17.1 on Windows.

## Which check to run

| You changed | Run |
|---|---|
| `src/pulse_timing.h` | [timing](#timing-checks), [protocol](#protocol-check-simulator), [J12 self-calibration](#j12-self-calibration-check) |
| `src/pio_pulse.cpp` (the PIO program) | change the copy in `tools/timing_check/pio_model.py` first, then [timing](#timing-checks) |
| `src/protocol.*` | [protocol](#protocol-check-simulator), [network](#network-check) |
| `src/wifi_config.h` | [protocol](#protocol-check-simulator) |
| `src/cal_store.*` | [calibration store](#calibration-store-check) |
| `src/extsync_cal.h` | [J12 self-calibration](#j12-self-calibration-check), [protocol](#protocol-check-simulator) |
| `src/tcp_link.*`, `src/web_link.*`, `src/dhcp_reply.h` | [network](#network-check) |
| The routing of a timing net, or a part in it | [signal simulation](#signal-simulation) |

No check replaces a measurement on a board: see the [first-board checks](FIRST_BOARD_CHECKS.md#first-board-checks).

## Timing checks

They compare the timing arithmetic of `src/pulse_timing.h`, step by step, with an independent model of the PIO
hardware.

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

**Read the output.** The scripts exit nonzero when they print mismatches or a boundary failure. Each result line
must still end in `mismatches 0` or `bad 0` (`bad = 0`), and each `boundary` line in `ok`. The full expected lines are in the
[README of the timing checks](../tools/timing_check/README.md#running).

## Protocol check (simulator)

`tools/piebv_sim/` builds the command protocol of the firmware (`src/protocol.cpp`) for a computer.
`scpi_check.py` sends SCPI commands to it and compares each reply with the expected text.

```
cd tools/piebv_sim
g++ -std=c++17 -O2 -I fake -I ../../src -o piebv_sim piebv_sim.cpp ../../src/protocol.cpp
python scpi_check.py
```

Expected result: `scpi_check: all checks passed`. A failed check prints its name, the reply and the expected
reply, and the exit code is 1. The same program is the simulated board for SCPI checks: see
[its README](../tools/piebv_sim/README.md).

## Calibration store check

It checks the flash record of the External Sync Out offset (`src/cal_store.h`) with a model of a flash sector (an
erase sets all bits, a write can only clear bits): the record encode and decode, an erased sector, one record, many
records, a full sector (one erase for each 256 writes), a write that the power cut at each byte, single-bit errors in
each position of the sector, and the page image of a write.

```
cd tools/cal_check
g++ -std=c++17 -O2 -Wall -Wextra -o cal_check cal_check.cpp      # cal_check.exe on Windows
./cal_check
```

Expected result: `cal_check: all checks passed`. A failed check prints its line, and the exit code is 1.
The check does not cover `src/cal_store.cpp` (the flash calls and the layout check at start): see
[check 4](FIRST_BOARD_CHECKS.md#check-4-external-sync-out-j12) of the first-board checks.

## J12 self-calibration check

It checks the measurement set and the calculation of the J12 self-calibration (`src/extsync_cal.h`) with simulated
detector data.

```
cd tools/extsync_cal_check
g++ -std=c++17 -O2 -Wall -Wextra -o extsync_cal_check extsync_cal_check.cpp      # .exe on Windows
./extsync_cal_check
```

Expected result: the last line is `extsync_cal_check: all checks passed`. A failed check prints its line, and the exit
code is 1. The check does not cover the phase detector, the ADC and the sequence in `src/main.cpp`: see
[its README](../tools/extsync_cal_check/README.md) and
[check 4](FIRST_BOARD_CHECKS.md#check-4-external-sync-out-j12) of the first-board checks.

## Network check

It runs the TCP link, the web server and the command protocol of the firmware against a model of lwIP. It checks what
happens to commands and replies when a host closes or resets the connection, when a second host connects and when lwIP
has no memory.

```
cd tools/net_check
g++ -std=c++17 -O1 -g -Wall -Wextra -fsanitize=address,undefined -DPIEBV_NET_CHECK \
    -I fake -I ../piebv_sim/fake -I ../../src -o net_check \
    net_check.cpp ../../src/tcp_link.cpp ../../src/web_link.cpp ../../src/protocol.cpp
./net_check
```

Expected result: `net_check: all checks passed`. A second check runs the TCP link against lwIP itself (the sources that
PlatformIO installed for the firmware: run `pio run` once before):

```
cd tools/net_check/lwip
sh build.sh
./lwip_check
```

Expected result: the last line is `lwip_check: all checks passed`. **Known limit:** `build.sh` fails under git-bash
on Windows with a compiler that is a native Windows program. The command lines to use in that case are in the
[README of the network checks](../tools/net_check/README.md#windows-build-by-hand).

## Signal simulation

`tools/signal_sim/` is a transmission-line simulation of the trigger, laser, External Sync Out and camera lines. It runs
the ngspice of KiCad 10 on the geometry of the routed board. The Rev 3 geometry must be regenerated for Rev 4 before you use these results.

```
cd tools/signal_sim
"%LOCALAPPDATA%\Programs\KiCad\10.0\bin\python.exe" rev3_sim.py
```

This is the form for the Windows command prompt. In git-bash, write `"$LOCALAPPDATA/Programs/KiCad/10.0/bin/python.exe"`.
The run takes about 1.5 minutes and writes `results_rev3.md`. The other scripts and the model are in
[its README](../tools/signal_sim/README.md).

## Source files and tools

| Path | Contents |
|---|---|
| `src/main.cpp` | Start-up, arming, crash watchdog |
| `src/protocol.*` | SCPI commands, on USB and on the network link |
| `src/pulse_timing.h` | Timing arithmetic and its checks |
| `src/pio_pulse.*` | PIO programs |
| `src/sync_clock.*` | 1 MHz SYNC clock |
| `src/clock_mode.*` | Clock DIP switch: 150 or 300 MHz at boot |
| `src/laser_gate.*` | Laser output gate |
| `src/board.h` | Pin map |
| `src/cal_store.*` | J12 offset in its own flash sector |
| `src/extsync_cal.h` | J12 self-calibration: measurement set and fit |
| `src/net_link.*` | Wi-Fi link of a Pico 2 W |
| `src/tcp_link.*`, `src/web_link.*` | TCP server, web server |
| `src/usb_net.*`, `src/dhcp_reply.h` | Network on the USB cable |
| `src/wifi_config.h` | Wi-Fi set-up values and flash record |
| `platformio.ini` | Build configuration (`pico2w` and `pico2`) |
| `tools/web_page.py`, `tools/firmware_version.py` | Build steps that `pio run` starts itself |
| [`tools/web_static/`](../tools/web_static/index.html) | Control page source. How it works: [design/GUI.md](design/GUI.md) |
| `tools/piebv_example.py` | Python example script |
| [`tools/piebv_sim/`](../tools/piebv_sim/README.md), [`tools/timing_check/`](../tools/timing_check/README.md), `tools/cal_check/`, [`tools/extsync_cal_check/`](../tools/extsync_cal_check/README.md), [`tools/net_check/`](../tools/net_check/README.md) | The simulator and the checks of this page |
| [`tools/signal_sim/`](../tools/signal_sim/README.md) | Signal simulation |
| `tools/reroute/` | Makes the present board and its fab files ([How the board was made](design/REROUTE.md#how-the-board-was-made)) |
| `tools/fab_check/` | Design file for the tool kicad-fab-check ([Fabrication check](design/REROUTE.md#fabrication-check)) |
| [`tools/jlc_cpl/`](../tools/jlc_cpl/README.md) | Corrects the JLC placement file to the footprints of JLC |
| [`tools/rev2/`](../tools/rev2/README.md), [`tools/eurocard/`](../tools/eurocard/README.md) | Earlier boards (history). In `tools/rev2`, `stats.py`, `cpl.py` and `images.sh` are still in use. |
