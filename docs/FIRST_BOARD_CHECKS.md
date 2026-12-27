# First-board checks

These are the acceptance checks for a newly built board. Do them before you connect a laser driver or a
camera. To set up a board that passed them, see [SETUP.md](SETUP.md). The parts, pins and test pads are
in the [hardware reference](../Hardware.md).

**Status:** Rev 4 has not completed these checks on hardware yet. The pulse outputs, the `DISARM`
delays and the radio range are not measured on a Rev 4 board yet.

**You need:** a multimeter, a scope with 50 Ω inputs and a 10× probe with a short ground spring, the 15 V
charger that you will use, and a Pico 2 W with the [firmware loaded](SETUP.md#set-up-the-board).

**Do the checks in this order.** The numbers are fixed, because other pages refer to them.

| Order | Check | Power |
|---|---|---|
| 1 | [Check 5: solder bridges](#check-5-solder-bridges) | none |
| 2 | [Check 2: supply voltages](#check-2-supply-voltages) | J17 |
| 3 | [Check 7: camera signal level](#check-7-camera-signal-level) | J17 and Pico USB |
| 4 | [Check 1: laser outputs](#check-1-laser-outputs) | J17 and Pico USB |
| 5 | [Check 8: status LEDs](#check-8-status-leds) | J17 and Pico USB |
| 6 | [Check 4: External Sync Out (J12)](#check-4-external-sync-out-j12) | J17 and Pico USB |
| 7 | [Check 6: clock switch](#check-6-clock-switch-j20) | J17 and Pico USB |
| 8 | [Check 10: fan supply](#check-10-fan-supply), if you use a fan | J17 |
| 9 | [Check 3: camera lines](#check-3-camera-lines) and, for EVK4 cameras, [check 9](#check-9-evk4-harness) | J17 and Pico USB |
| 10 | [Network checks](#network-checks), if you use Wi-Fi | J17 and Pico USB |

- Send the commands from the console of the [control page](CONNECTING.md#control-page-of-the-board) or
  from a [serial terminal](CONNECTING.md#usb-serial).
- Steps marked **first board only** examine the design, not the assembly of one board. Do them one time,
  on the first board that you build.
- If a check fails, stop. Do not connect a laser driver or a camera to that board.

## Check 1: laser outputs

**No laser driver connected.** Set J18 and J19 to 1-2 (50 Ω mode; verify the switches with a meter), connect J7 and J8 to scope inputs with
**50 Ω termination**, fit J11 on 1-2, and send `:OUTP ON`.

| Do | Pass |
|---|---|
| Measure +12V at C17 | 11.54–12.05 V (typically 11.8 V) |
| Measure `LASER_PWR_OK` (U13 pins 1 and 8) | about 12 V |
| Look at the amplitude on J7 and J8 | 0 V to 4.53–5.14 V (typically 4.79 V) |
| Send `:PULS:DOUB:DEL 10 US`, then `:PULS:DOUB:DEL 13 NS` | J8 rises 10.000 µs, then 13.3 ns after J7 |
| Send `:FREQ 3000`, then `:FREQ 7000`. Look at the marker (Trigger1, J1 pin 4) for some minutes. | The marker rises with every Laser 1 pulse |
| Send `:OUTP ON` and look at the first pulse | Full width |
| Let a script send `:OUTP ON` and `DISARM` in a loop, as fast as it can | No two Laser 1 pulses are closer than 1/FREQ |
| Send `DISARM` | J7 and J8 stay at 0 V |
| Power-cycle the board (unplug both J17 and the Pico's USB) | J7 and J8 stay at 0 V |
| While ARMED with pulses, unplug J17, then plug it in again | J7 and J8 are at 0 V while J17 is unplugged, and there is no stray pulse when you plug it in |
| Send `:PULS:WIDT 20 NS` | The pulse reaches full height on J7 and J8 |
| Set J18 and J19 to 2-3 and the scope at 1 MΩ, at the end of a 2 m cable (or your longest cable) | 0 V to 4.55–5.08 V, with at most about 5 % overshoot (5.3 V) |

Send `DISARM` and open J11. Then set J18 and J19 to the mode that you need and verify the switches with a meter.

**First board only: watchdog restart.** With the board ARMED, force a watchdog restart with a debugger, as
described in [Boot and arming](design/FIRMWARE_HW.md#boot-and-arming). **Pass:** J7 and J8 are at 0 V
after the restart. This is the only exception to the rule "DISARM and open J11 before you use a debugger":
do it only into 50 Ω scope inputs, with no laser driver connected.

## Check 2: supply voltages

Use the charger that you will use with the board.

| Do | Pass |
|---|---|
| Measure `VBUS_PD` at C12 | about 15 V |
| Measure +12V at C17 | 11.54–12.05 V |
| Look at the LED `12V OK` | lit |

If `VBUS_PD` stays at 5 V, the charger did not give 15 V: the lasers stay disabled and the logic runs. Use
a charger of 30 W or more.

## Check 3: camera lines

First do [check 7](#check-7-camera-signal-level). Then connect the harness and **one** camera. Use a fast
probe with a short ground at the **camera end** of the harness. Open J11, so that the lasers stay off, and
send `:OUTP ON`, because the trigger runs only while ARMED.

| Do | Pass (J22 open, 1.8 V) |
|---|---|
| Measure pixel reset, trigger and sync | Clean levels of 0 V and about 1.8 V |
| Look at the overshoot of each edge | Near the simulated values: a peak of 2.18 V, and −0.34 V after a falling edge. IDS gives no limit for its inputs, so record your values. |
| Make sure that the camera does not drive pin 5 (sync) | Pin 5 carries only the clock of the board. If not, set the camera to sync slave. |

Send `DISARM`. Connect the other cameras only after this check.

## Check 4: External Sync Out (J12)

Set J21 to 1-2 (verify the switch with a meter), and connect J12 to a scope input with **50 Ω termination**. Open J11: the lasers then stay
off. Leave the trigger source at `:OUTP:TRIG:SOUR MARK` (the default).

| Do | Pass |
|---|---|
| Restart the board and do not arm | J12 and the camera trigger lines stay at 0 V. The sync clock runs. |
| Send `:OUTP ON` | One pulse on J12 for each period, 0 V to 4.53–5.14 V, with the marker width, together with the camera trigger |
| Send `DISARM` | J12 and the trigger lines go to 0 V. The sync clock runs. |
| [Calibrate J12](SETUP.md#calibrate-j12) | The code is `0`. The measured value is −10 ns to +31 ns. The remaining value is within ±3.333 ns. |
| Send `:SYST:ERR?` and `:OUTP:EXTS:STOR?` | `0,"No error"` and `1` |
| Power-cycle, then send `*RST` and `:OUTP:EXTS:OFFS?;STOR?` | The offset is the same, and `1` |
| Send `:OUTP:TRIG:SOUR CH1` while DISARMED | The trigger lines and J12 stay at 0 V |
| Send `:OUTP ON`, then `DISARM` | Both carry one pulse of the laser pulse width for each period, with the same offset. Both go to 0 V after `DISARM`. |
| Send `:OUTP:TRIG:SOUR MARK`. Put J21 on 2-3 and the scope at 1 MΩ, at the end of a 2 m cable. Arm. | 4.55–5.08 V, with a peak of at most about 5.3 V |
| Unplug J17 (Pico on USB only), also while ARMED | J12 stays at 0 V |
| Send `:PIX:GATE OFF` and look at pin 3 (pixel reset) of each camera port | High all the time |
| Send `:DIAG:HARD?` | `"OK"` |

Record the measured value, the offset, the remaining value and the settings of J21 and J22 in your notes
for this board. Send `DISARM`. Put J21 on the mode that you need. If you changed J21 or J22, calibrate again.

**First board only:**

1. **Repeat test.** Calibrate ten times, also after ten `:OUTP ON` / `DISARM` cycles and after a power
   cycle. Record the spread of the measured value.
2. **Compare with a scope.** Send `:OUTP:EXTS:OFFS 0` and arm. Measure J12 with 50 Ω termination, and
   Trigger1 at J1 pin 4 with the 10× probe and ground spring.
   - Measure at the 50 % points of the rising edges (J12 about 2.4 V, Trigger1 0.9 V), then at the falling
     edges.
   - Deskew the two scope channels first, and subtract the delay of the J12 cable (RG-58: about
     5.05 ns/m). Positive = J12 later.
   - Send `DISARM` and calibrate. The measured value is the mean for the rising and the falling edges. If
     it differs from the scope by a constant value, record it: the constant `kExtSyncCalBiasFs` in
     `src/board.h` can then be corrected.
   - To set a value by hand, send the scope value with the opposite sign while DISARMED and at 150 MHz.
     Example: J12 is 11.4 ns late, so send `:OUTP:EXTS:OFFS -11.4 NS`. The board uses −13.333 ns (2 steps).
     **Pass:** a new measurement gives at most half a step (3.333 ns; here −1.9 ns).
3. **Calibration without the charger.** Unplug J17 and send `:OUTP:EXTS:CAL?`. **Pass:** the code is
   `-241`, `:SYST:ERR?` gives `-241,"Hardware missing;no Sync Out pulse: 15 V supply missing?"`, and
   `:OUTP:EXTS:OFFS?` gives the same value as before. Send `:OUTP ON`, then `:OUTP:EXTS:CAL?`. **Pass:** the
   code is `-221`. Send `DISARM`.
4. **Settings after a calibration.** Send `:FREQ 2 KHZ`, `:MARK:WIDT 5 US` and `:PIX:GATE ALW`. Fit J11 on
   1-2 and calibrate. **Pass:** J7 and J8 stay at 0 V during the calibration, the queries give the set
   values after it, and the trigger lines and J12 are at 0 V. Open J11 and send `:OUTP ON`. **Pass:** the
   marker has the set period and width.
5. **Flash storage.** Set up Wi-Fi (`:SYST:COMM:WLAN ON`), set three different offsets, then power-cycle.
   **Pass:** the last offset and the Wi-Fi set-up are both there (`:OUTP:EXTS:OFFS?`,
   `:SYST:COMM:WLAN:SSID?`, and `:SYST:COMM:WLAN:SAV?` gives `1`). Store the Wi-Fi set-up with another name
   and power-cycle. **Pass:** the offset is the same. Set an offset while the board is on the network.
   **Pass:** the link comes back (`:SYST:COMM:WLAN:LINK?`).

## Check 5: solder bridges

Do this check **before the first power-up on J17,** with nothing plugged in.

| Do | Pass |
|---|---|
| Look at the leads of J17 (gaps as small as 0.27 mm), U20 (0.5 mm pitch), and U16 and U17 (0.65 mm pitch) | No bridge between adjacent pins |
| Measure `VBUS_PD` against GND, CC1 and CC2, at J17 and U14 | No short |
| Measure U14 pin 1 against pin 2 (GND), and pin 8 against pin 9 (CFG1) | No short |
| Measure `+5V_PD` and `+5V` against GND, at U16 | No short |
| Measure U17 OUT (pins 11 and 12) against ADJ (pin 10) | No short |
| Look at the four shell legs of J17 | All four are soldered (they get no solder paste) |

## Check 6: clock switch (J20)

Verify the actuator positions with a meter before first power.

| Do | Pass |
|---|---|
| With J20 OFF and no power: measure PCB pin 1 to Pico pin 14 (GP10) | about 1 kΩ (R29) |
| Measure PCB pin 2 to GND | Continuity |
| With J20 OFF, measure PCB pin 1 to pin 2 | No continuity |
| Set J20 ON and measure PCB pin 1 to pin 2 | Continuity |
| Start with J20 OFF and send `:DIAG:CLOC?;CLOC:MODE?` | `150000000;"STANDARD"` |
| Set J20 ON, power-cycle, and send it again | `300000000;"OVERCLOCK (DIP switch ON)"` |

Set J20 OFF and power-cycle. If you will use 300 MHz, first do the
[soak test](../Hardware.md#clock-switch-j20-300-mhz-overclock) with each Pico.

## Check 7: camera signal level

**No camera connected.** Fit the Pico. Use TP9 (`GND`) as the reference. Change J22 with the power off.

| Do | Pass |
|---|---|
| J22 **open**: measure TP8 (`VCAM`) and TP7 (`1V8`) | Both 1.76–1.84 V |
| Look at the white LED `3V3` (D1) | Dark |
| Measure TP6 (`3V3`) | 3.2–3.4 V |
| Measure U20 pin 4 (PR1) | The same level as TP6 |
| **Fit** J22: measure TP8 | The level of TP6, less a few mV |
| Look at D1, and measure U20 pin 4 | Lit, and about 0.55 V |
| **Remove** J22: measure TP8 | 1.76–1.84 V again |

If TP8 is not at 1.8 V with J22 open, **do not connect an IDS camera.** Examine R34 and R70 (10 kΩ each, from
PR1 to +3V3) and look for solder bridges at U20. Measure TP8 again each time before you connect an IDS
camera.

**First board only: failed 1.8 V supply.** With J22 open and no camera connected, hold the output of U9
(TP7) low. **Pass:** TP8 does not go to 3.3 V.

## Check 8: status LEDs

Connect the laser outputs to 50 Ω scope inputs, as in [check 1](#check-1-laser-outputs).

| Do | Pass |
|---|---|
| Connect the 15 V charger, then a charger or port that gives only 5 V | `12V OK` (D2) is lit with 15 V, and dark with 5 V |
| Send `:OUTP ON` with J11 on 1-2 and `12V OK` lit | `ARMED` (D3) is lit |
| Remove one condition at a time: send `DISARM`; put J11 on 2-3; unplug J17 | D3 goes dark each time |
| Arm at `:FREQ 1`, then at `:FREQ 1000` | `L1` (D4) and `L2` (D5) flash once for each pulse pair, then are on continuously |
| Look at `SYNC` (D6) | It follows the marker |
| Send `:PULS:WIDT 20 NS` | D4 and D5 still light |
| Send `DISARM` | D4, D5 and D6 are dark |

## Check 9: EVK4 harness

Only for EVK4 cameras. Do the continuity table and the powered check of the
[EVK4 harness](EVK4_HARNESS.md#test-before-you-connect-a-camera) before you connect a camera. Then connect
one camera and measure between SYNC_IN_P and SYNC_IN_N. **Pass:** 2.5 V or more when high. The harness has
no resistors: they are on the board (R52–R63).

## Check 10: fan supply

Only if you use a fan (one 12 V fan of 40 mm, 200 mA maximum). **Do not fit a shunt on J23:** it shorts the
fan supply to ground.

| Do | Pass |
|---|---|
| With the 15 V charger and no fan, measure J23 pin 1 (`+`) against pin 2 | 11.5–12.5 V |
| Connect the fan (`+` = pin 1; the header has no key) | The fan starts |
| Start the fan at the lowest and the highest input (about 14.2 V and 15.75 V on `VBUS_PD`), cold and warm | It starts each time. If not, use a fan with a lower rated current. |
| Feel or measure U24 after 10 minutes with the fan running | Record it. The temperature of U24 was not measured in the design, so there is no limit here. |

## Network checks

Do these checks with **J11 open** (no laser output), at 150 MHz. To set up the link, see
[Network (Wi-Fi)](CONNECTING.md#network-wi-fi).

**Each board:**

1. **Power-up of the radio.** Send `:SYST:ECHO ON`, then `:SYST:COMM:WLAN:SSID "…"`,
   `:SYST:COMM:WLAN:PASS "…"` and `:SYST:COMM:WLAN ON` over USB. **Pass:** the reply
   `OK :SYST:COMM:WLAN 1 …` comes in less than 8 s, and `:DIAG:RES:CAUS?` does not give `WATCHDOG`.
2. **Join.** **Pass:** `:SYST:COMM:WLAN:LINK?;IPAD?` gives `CONNECTED` and an address. Note the time from
   `WLAN ON`.
3. **Stored set-up.** Power-cycle. **Pass:** the board joins again without a command,
   `:SYST:COMM:WLAN:SAV?` gives `1` and `:DIAG:WATC:RES?` gives `0`. Then send `:SYST:COMM:WLAN OFF` and
   `:SYST:COMM:WLAN ON` three times. **Pass:** the board joins each time.
4. **Commands over the network.** Connect to port 4242 and send `*IDN?`, some queries, a setting, `:OUTP ON`
   and `DISARM`. **Pass:** the results are the same as on USB, and a second connection gets `ERR busy`.
   - Open and close a connection ten times (`nc -z <address> 4242`). **Pass:** `:DIAG:WATC:RES?` stays 0 and
     the next connection works.
   - Connect a second host (it gets `ERR busy`), close both, and within a minute send
     `:SYST:COMM:WLAN OFF` and `:SYST:COMM:WLAN ON` over USB. **Pass:** the board joins and takes a
     connection again.

**First board only:** these examine the design. They have no other proof on a board yet.

5. **`DISARM` delay.** Put a scope on Pico pin 17 (GP13, CH1). Send `DISARM` over the network and over USB
   while the other link sends queries continuously (for example
   `:FREQ?;:PULS:WIDT?;DOUB:DEL?;:OUTP?;:DIAG:HARD?`). Record the time from the command to the end of the
   pulses on each link. Then, while ARMED, send `DISARM` and close the connection without reading:
   `python3 -c "import socket; s=socket.create_connection(('<address>',4242)); s.sendall(b'DISARM\n'); s.close()"`.
   **Pass:** the board disarms each time.
6. **Pulse timing with network traffic.** Measure the pulse width, the CH1-to-CH2 delay and the sync period
   while a host sends queries continuously over the network. **Pass:** the values do not change.
7. **Lost network.** While connected and ARMED (J11 open), with a host that polls over the network, switch
   the access point off. **Pass:** `:SYST:COMM:WLAN:LINK?` over USB gives `JOINING,"link lost"` and later
   `JOINING,"network not found"`; USB commands answer; `DISARM` over USB acts without a delay that you can
   see; and `:DIAG:WATC:RES?` stays 0. Switch it on. **Pass:** the board joins again.
8. **Lost host.** Disconnect the host computer from the network without closing the connection. **Pass:**
   `:SYST:COMM:WLAN:CLI?` gives `""` after about 11 s (idle connection).
9. **Wrong passphrase, unknown network.** **Pass:** `:SYST:COMM:WLAN:LINK?` gives `JOINING` with the reason,
   not `FAULT`, and USB commands answer. Then read it for some hours of normal use at the place of use.
   **Pass:** no `FAULT`. After a `FAULT`, `:SYST:COMM:WLAN ON` must start the radio again.
10. **300 MHz.** Fit J20 and power-cycle. **Pass:** the stored set-up joins the network; `WLAN ON` with a new
    name gives error 101 (`Set-up not stored`), and `:SYST:COMM:WLAN:SAV?` gives `0`. This is outside the
    RP2350 specification and may not work on every Pico.
11. **Range.** Read `:SYST:COMM:WLAN:RSSI?` at the place of use and record it. The copper of the board under
    the antenna shortens the range.
12. **Interference.** While ARMED, look at the camera sync, trigger and pixel-reset lines and at the laser
    outputs with a scope while a host sends queries continuously. For the laser outputs, use 50 Ω scope
    inputs with no laser driver connected, and close J11 only for this measurement. **Pass:** no difference
    from the signals with the radio off.
