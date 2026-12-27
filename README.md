# PiEBV

PiEBV is a pulse-timing box for particle image velocimetry (PIV), built around a Raspberry Pi
Pico 2 W. It triggers two laser drivers and synchronizes up to six event cameras. The board serves
its own control page: connect a USB cable, open `http://192.168.242.1/` in a browser, and set the
pulses. The computer needs no program for this (tested with Windows 11). Wi-Fi, a serial port and Python scripts work too.

> **Status:** This firmware and documentation are for board **Rev 4** (the revision is printed on
> the board). Rev 3 was tested at 150 and 300 MHz, with the network link and control page over USB
> and Wi-Fi. Rev 4 has not completed the same hardware tests. **Not measured yet:** the pulse outputs
> on an oscilloscope, the `DISARM` delays and the radio range. Thus always check the outputs with a
> scope before you connect a laser driver.
>
> **Rev 2 board:** set the trigger jumper J10 to 2-3, and never fit a shunt across all three pins of
> J10. The other differences are in
> [Rev 2 board with this firmware](docs/design/HISTORY.md#rev-2-board-with-this-firmware).

## Quick start

You need: the assembled board, a Pico 2 W with pin headers, a micro-USB **data** cable, a USB-C PD
charger that offers 15 V (30 W or more), up to two jumper shunts, and a scope with 50 Ω inputs. To build
the firmware you need Python and Git.

**Is the board newly built?** Then do the [first-board checks](docs/FIRST_BOARD_CHECKS.md) also. The
check for solder bridges comes before step 3, the other checks before step 6.

1. **Load the firmware,** with the Pico out of the board. Download the built image
   [`firmware/piebv_pico2w.uf2`](firmware/piebv_pico2w.uf2). Hold **BOOTSEL** on the Pico while you
   connect its USB cable to the computer. Copy the image to the drive `RP2350`. Then disconnect the
   cable. (To build the image yourself, see [Building from source](docs/FIRMWARE_BUILD.md).)
2. **Prepare the board.** Seat the Pico with its components up and its USB connector at the board
   edge marked `CONTROL / PROGRAM` (the BNC connectors are at the opposite edge): the other way round
   can destroy it. Set J18, J19 and J21 to the position marked `50Ω` (pins 1-2), and verify the
   actuator contact direction with a meter before you apply power. Leave J11 and J22 empty, set J20
   to OFF (150 MHz), and never fit a shunt on J23 (the fan supply). Connect no laser driver and no
   camera.
3. **Connect the power and the computer:** the 15 V charger to J17, and the Pico's micro-USB to the
   computer. The green LED `12V OK` comes on.
4. **Open `http://192.168.242.1/`** in a browser. The page shows the identity of the board and
   `DISARMED`. (The second way is a [serial terminal](docs/CONNECTING.md#usb-serial): send `*IDN?`,
   and the reply starts with `PiEBV,`.)
5. **Check the laser outputs with a scope.** No laser driver is connected, so you can arm. Connect
   J7 and J8 to 50 Ω scope inputs. Fit a shunt on the pin pair marked `ON` (pins 1-2) of J11. Click
   **ARM** two times. Both outputs must give pulses from 0 V to about 4.8 V: 100 ns wide, 1000 pairs
   each second, J8 10 µs after J7. Click **DISARM**: both must stay at 0 V. Then open J11.
6. **Connect the equipment.** Read the [safety rules](docs/SAFETY.md). Make sure that the page shows
   `DISARMED` and that J11 is open. Then do steps 8 to 11 of [SETUP.md](docs/SETUP.md#set-up-the-board):
   the output modes, the camera level check, one camera first, and the first armed run.

[docs/SETUP.md](docs/SETUP.md) gives each step in full, with the settings for other equipment. If
something does not work, see [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

## Safety

### The short version

1. **The lasers start off.** At every power-up and every reset the laser outputs are DISARMED. They
   pulse only after an arming: **ARM** on the page, or the command `:OUTP ON`.
2. **`DISARM` stops them at once:** the button or the Esc key on the page, or the word `DISARM` in a
   terminal. `:OUTP OFF` also stops them.
3. **Three things must all be true** for the lasers to pulse. Remove any one and they stop:
   - the firmware is ARMED;
   - a shunt is on **J11 pins 1-2** (or a closed E-stop switch is wired there);
   - a 15 V USB-C charger is plugged into **J17**.
4. **Unplugging the computer does not stop the lasers,** and neither does closing the page or a lost
   network link. Use J11 or J17 for that.
5. **There is no password.** Each computer that can reach the board on the network can arm the
   lasers. Use Wi-Fi only on a network that you control.
6. **Set each output's mode (J18, J19, J21) before you connect anything to it.** Use 1-2 for 50 Ω or 2-3 for Hi-Z, and verify the switch with a meter.
7. **One laser driver per output.** Never split an output with a BNC tee, and never join J7 and J8.
8. **Cameras:** build the harness with wires 2, 3, 4, 5 and 7 only, and set every camera to sync
   slave. **Never fit J22 with an IDS camera connected:** 3.3 V can destroy its inputs.

All the rules are in [docs/SAFETY.md](docs/SAFETY.md). Read them before you arm the lasers for the
first time.

## What it does

| Output | Connector | What it is for |
|---|---|---|
| **Laser 1** (CH1) | BNC J7 | Trigger for the first laser driver: a 5 V pulse of the set width, at the set frequency |
| **Laser 2** (CH2) | BNC J8 | Trigger for the second laser driver: the same pulse, exactly the set delay after Laser 1 |
| **Sync** | Camera ports J1–J6 | A steady 1 MHz clock that all six cameras keep time by. It always runs. |
| **Trigger** (the marker) | Camera ports J1–J6 | A pulse at the same instant as every Laser 1 pulse, only while ARMED. Each camera records it as a timestamp in its data. |
| **Pixel reset** | Camera ports J1–J6 | Holds the camera sensors blank between pulse pairs (optional) |
| **External Sync Out** | BNC J12 | The same pulse as the camera trigger, for other equipment: a 5 V pulse, only while ARMED |

- Times are set in steps of **6.667 ns**, or **3.333 ns** with the 300 MHz clock switch J20. The page
  and every query show the exact value that the hardware makes.
- Both laser pulses share one width and one frequency.
- The firmware sets **no laser-driver limits** (pulse width, duty, spacing). Set what your driver is
  rated for.
- To run the cameras without the lasers, open J11 first, then arm.

PiEBV was designed for two **PicoLas LDP-V** laser-diode drivers (models 10-70 and 240-100) and six
**IDS uEye UE-39B0XCP-E** event cameras (1.8 V signals). It can also drive six **Prophesee EVK4**
cameras (3.3 V signals, with the [EVK4 harness](docs/EVK4_HARNESS.md)). Other drivers with a 5 V
trigger input should work too, with the output mode (J18, J19) set to match their input.

## The board

![The board from the top](docs/img/render_top.png)

The board is a **EuroCard, 160 × 100 mm**. It fits EuroCard card guides (2.5 mm border)
and slotted enclosures. One part is in that border: the pads of R70 start 2.2 mm from the top edge.
Make sure that a metal guide does not touch R70: see [Hardware.md](Hardware.md#mechanical-data-and-enclosure).

| Ref | What | Connect to |
|---|---|---|
| Pico micro-USB (`CONTROL / PROGRAM — PICO MICRO-USB`) | Control page, commands and firmware | The computer |
| **J17** (`POWER ONLY — USB-C PD 15 V`) | Power only, USB-C | A USB-C PD charger that offers 15 V |
| **J7**, **J8** | Laser 1 and Laser 2, BNC | The trigger input of one laser driver each |
| **J12** | External Sync Out, BNC | Equipment that must follow the camera trigger |
| **J1–J6** | Camera ports | The I/O cable of one camera each |
| **J11** | Laser enable | A shunt on 1-2, or a normally-closed E-stop switch |
| **J18**, **J19**, **J21** | Output mode of J7, J8 and J12 | Switch: 1-2 for a 50 Ω input, 2-3 for a high-impedance input; verify with a meter |
| **J20** | Clock DIP switch | OFF (150 MHz), or ON (300 MHz overclock). Leave it OFF unless this Pico passed the [soak test](Hardware.md#clock-switch-j20-300-mhz-overclock). |
| **J22** | Camera signal level | Nothing (1.8 V, IDS), or a shunt (3.3 V, EVK4) |
| **J23** | Fan supply | One 12 V fan, 200 mA maximum. Not a jumper: a shunt shorts the fan supply to ground. |

The jumpers and switches are described in [docs/SETUP.md](docs/SETUP.md#jumpers-and-switches). The pins, the ratings, the LEDs
and the test points are in [Hardware.md](Hardware.md).

## Connecting

| Way | Address | Use it for |
|---|---|---|
| Control page, USB cable | `http://192.168.242.1/` | The easiest way. It can also set up the Wi-Fi link. |
| Control page, Wi-Fi | `http://<address>/` | Control from another computer on the network |
| Serial port, USB cable | The Pico's serial port | A terminal or a script |
| Network link, Wi-Fi | `<address>`, TCP port 4242 | A script on another computer |

**To use Wi-Fi,** open the page on the USB cable while DISARMED. In the card *Network (Wi-Fi)*, type
the network name and the passphrase and click **Join and Store**. The card then shows the address.
A Wi-Fi host cannot change this set-up.

The details, the network limits and the scripts are in
[docs/CONNECTING.md](docs/CONNECTING.md).

## Most-used commands

The console at the bottom of the page and the serial terminal take the same commands.

| Command | What it does |
|---|---|
| `:FREQ 15` | Sets 15 pulse pairs per second |
| `:PULS:WIDT 100 NS` | Sets the width of both laser pulses |
| `:PULS:DOUB:DEL 10 US` | Sets the time from the Laser 1 pulse to the Laser 2 pulse |
| `:OUTP ON` | Arms: the laser outputs, the camera trigger and J12 start |
| `DISARM` | Stops them at once |
| `:FREQ?;:PULS:WIDT?;DOUB:DEL?;:OUTP?` | Reads the values in use and the arm state (`1` = armed) |
| `:SYST:ERR?` | Reads the next error, or `0,"No error"` |
| `:SYST:ECHO ON` | Gives a reply to each setting and error, for a terminal |
| `*IDN?` | Reads the identity and the firmware version |
| `*RST` | Disarms and sets the default settings |

A number without a suffix is in seconds or hertz. A setting gives no reply: read `:SYST:ERR?` after
it. All commands, limits and errors are in [docs/COMMANDS.md](docs/COMMANDS.md).

## Documentation

**Use the device**

| Page | What it holds |
|---|---|
| [docs/SETUP.md](docs/SETUP.md) | Set up a board step by step; jumpers, J12, seating the Pico, power |
| [docs/SAFETY.md](docs/SAFETY.md) | The safety rules |
| [docs/CONNECTING.md](docs/CONNECTING.md) | Control page, Wi-Fi, serial port, Python scripts |
| [docs/COMMANDS.md](docs/COMMANDS.md) | Command reference (SCPI), timing limits, errors |
| [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) | Symptoms, causes and fixes |
| [Hardware.md](Hardware.md) | Hardware reference: pins, connectors, limits, ratings, LEDs |

**Build a board or a harness**

| Page | What it holds |
|---|---|
| [fab/jlc/JLC_ORDER.md](fab/jlc/JLC_ORDER.md) | The JLCPCB order checklist |
| [docs/MANUFACTURING.md](docs/MANUFACTURING.md) | Fabrication and assembly notes |
| [docs/FIRST_BOARD_CHECKS.md](docs/FIRST_BOARD_CHECKS.md) | Acceptance checks for a newly built board |
| [docs/EVK4_HARNESS.md](docs/EVK4_HARNESS.md) | The harness for Prophesee EVK4 cameras |

**Develop**

| Page | What it holds |
|---|---|
| [docs/FIRMWARE_BUILD.md](docs/FIRMWARE_BUILD.md) | Build the firmware and run its checks |
| [docs/DESIGN_NOTES.md](docs/DESIGN_NOTES.md) | Index of the design notes: reasons, analysis, verification, earlier board revisions |
| [tools/web_page.py](tools/web_page.py), [tools/piebv_sim](tools/piebv_sim/README.md) | The board control-page build step, and the simulator for SCPI checks without a board |

## Repository layout

| Path | Contents |
|---|---|
| `src/`, `platformio.ini` | Firmware and its build configuration (`pico2w` and `pico2` builds) |
| `PiEBV_Pico.kicad_pro` / `.kicad_sch` / `.kicad_pcb` | KiCad project of the 4-layer board |
| `libs/`, `fp-lib-table`, `sym-lib-table` | Project-local KiCad symbols and footprints |
| `fab/` | Master parts list, gerbers and drill files, JLCPCB assembly files |
| `tools/` | Control page assets, example script (`piebv_example.py`), simulator, checks, and board scripts. Most folders have a README. |
| `docs/` | The documentation pages, the design notes (`docs/design/`), the images (`docs/img/`) and earlier review reports (`docs/reports/`) |

## License

PiEBV is distributed under **OCL v1.1 + RnD v1**: the
[Open Community License v1.1](https://github.com/OpenCommunityLicence/OpenCommunityLicence)
with the add-on condition
[Research & Development v1](https://github.com/OpenCommunityLicence/OpenCommunityLicence/blob/main/addons/RnD-v1.md).
The full text is in [LICENSE](LICENSE). The board silkscreen shows `OCL v1.1 + RnD v1`.

Summary (for orientation only; the text in [LICENSE](LICENSE) applies):

- **Non-commercial use:** you may use, copy, modify and hack PiEBV. If you distribute a
  derivative, you must distribute it under OCL and keep the RnD v1 condition.
- **Commercial use:** only for internal research and development: experiments and prototyping
  to develop your own creations that are not derived from PiEBV. You must not use PiEBV or its
  derivatives for manufacturing outside this scope without a separate business licence. You
  must not copy or replicate them for a commercial purpose without a separate business licence
  or repair licence, except for your internal right to repair.
- **Text and data mining:** systematic or automated text or data mining of PiEBV is not
  permitted without explicit permission.
- Components that are under a licence that is not compatible with OCL keep their own licence.
