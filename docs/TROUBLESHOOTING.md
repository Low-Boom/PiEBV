# Troubleshooting

Find the symptom, then do the fix. The error numbers are explained in the
[command reference](COMMANDS.md#errors). The list of all pages is in the [README](../README.md).

You can send the commands in this page from the console of the control page or from a serial terminal.

**Contents:** [Control page and USB](#control-page-and-usb) · [Commands and errors](#commands-and-errors) ·
[Laser outputs](#laser-outputs) · [Cameras](#cameras) · [J12, External Sync Out](#j12-external-sync-out) ·
[Wi-Fi](#wi-fi) · [Restarts and firmware](#restarts-and-firmware)

## Control page and USB

| Symptom | Likely cause | Fix |
|---|---|---|
| The page at `http://192.168.242.1/` does not open | The cable is in J17 (power only) or is a charge-only cable; the address was typed without `http://`; the Pico is in bootloader mode (a drive named `RP2350` appears); the `pico2` firmware image is loaded, which has no control page; or two boards are connected (all boards have the same USB address) | Use the Pico's micro-USB port with a data cable, type the full address, and connect one board only. In bootloader mode, copy `firmware.uf2` (the `pico2w` image) to the drive. |
| The page at the Wi-Fi address does not open | The board is not on the network, or its address changed | Open the page over the USB cable and read the card *Network (Wi-Fi)*, or send `:SYST:COMM:WLAN:LINK?;IPAD?`. Then see [Wi-Fi](#wi-fi). |
| No serial port appears | The cable is in J17 (power only); a charge-only cable; or the Pico is in bootloader mode (a drive named `RP2350` appears) | Use the Pico's port with a data cable. In bootloader mode, copy `firmware.uf2` to the drive, or unplug both J17 and the Pico's USB. |
| The serial port opens but nothing appears | The firmware sends no greeting, gives no reply to a setting and does not echo what you type | Type `*IDN?`. Turn on local echo. Send `:SYST:ECHO ON` to get a reply to each setting and error. |
| Commands work in the terminal but no replies arrive | The terminal has DTR off | Turn DTR on in the terminal settings |
| The serial port vanishes and an `RP2350` drive appears | The port was opened at 1200 baud, which restarts the Pico into its bootloader | Use any other baud rate. Copy `firmware.uf2` to the drive, or unplug both J17 and the Pico's USB. |

## Commands and errors

| Symptom | Likely cause | Fix |
|---|---|---|
| A setting has no effect, and no reply comes | A setting gives no reply. A rejected setting changes nothing, and its error goes into the error queue. | Send `:SYST:ERR?` until it gives `0,"No error"`, or send `:SYST:ECHO ON` |
| `-113,"Undefined header;…"` | A typo, or a short form that does not exist. For every command: XON/XOFF flow control. | Compare with the [command reference](COMMANDS.md). Set flow control to None. |
| `-109,"Missing parameter"` | A setting without a value, for example `:FREQ` on its own | Add `?` to read a value: `:FREQ?` |
| `-222,"Data out of range;longer than 4.29 s"` for a time | A time without a suffix is in seconds | Add the suffix: `:PULS:WIDT 100 NS` |
| `-221,"Settings conflict;DELAY must leave >= WIDTH …"` | DELAY + 2 × WIDTH is longer than 1/FREQ | Shorten the delay or the pulse width, or lower the frequency. The text gives the longest permitted DELAY. |
| `-221,"Settings conflict;MARKERWIDTH must be <= half the period …"` at a high frequency | The marker (2 µs by default) is longer than half the period | Shorten the marker width (`:MARK:WIDT`) first. The text gives the limit. |
| `-240,"Hardware error;…"`, or `:DIAG:HARD?` is not `"OK"` | The pulse hardware did not start | Load the firmware again. If it continues, report the `:DIAG:HARD?` reply. |
| `-350,"Queue overflow"` | More than 8 errors were not read | Read the error queue with `:SYST:ERR?`, or send `*CLS` |
| Replies stop, or `:DIAG:TXDR?` keeps rising | The host does not read the replies | Read every reply line. On Wi-Fi, also check the signal level (`:SYST:COMM:WLAN:RSSI?`). |

## Laser outputs

| Symptom | Likely cause | Fix |
|---|---|---|
| `ARMED` on the page (`:OUTP?` gives `1`), but no laser pulses | J11 is not on 1-2; J17 is unplugged or the charger does not give 15 V (`12V OK` is dark); or the start hold-off is not over (`:OUTP:PEND?` not 0) | Check each one. Measure `VBUS_PD` at C12 (about 15 V) and +12V at C17 (about 11.8 V; the outputs stay off outside 10.6–13.3 V). |
| No pulses after a restart | The board always starts DISARMED | Arm again |
| About 12 V pulses on the scope | J18/J19 on 1-2 (50 Ω mode) into a 1 MΩ scope input | Set the scope to 50 Ω, or move the shunt to 2-3 for a high-impedance load |
| About 2.5 V pulses at the laser driver | J18/J19 on 2-3 (Hi-Z mode) into the driver's 50 Ω input | Move the shunt to 1-2 |
| About 3.5 V into 50 Ω, or about 12 V open | No shunt on J18/J19 of that output | Fit the shunt: 1-2 for 50 Ω, 2-3 for Hi-Z |
| About 3 V pulses at the laser driver | Two 50 Ω loads on one output, for example a tee into a scope input and the driver | Remove the tee. Watch with a high-impedance scope probe, or on R17 pin 1 (CH1; the same net as Pico pin 17) or R18 pin 1 (CH2; Pico pin 16). |

## Cameras

| Symptom | Likely cause | Fix |
|---|---|---|
| Cameras get no trigger | The board is DISARMED: the trigger runs only while ARMED. Or the start hold-off is not over (`:OUTP:PEND?` not 0). | Arm. If the lasers must stay off, open J11 **first**. |
| Cameras do not synchronize | A camera is set as sync master | Set every camera to sync slave |
| All cameras stay in pixel reset | `:PIX:GATE ARMed` or `ALWays`, with a window that leaves little free time (`:PIX:WIND?`) | Check `:PIX:LEAD` and `:PIX:LAG`, or send `:PIX:GATE OFF` |
| Cameras see no events around the laser pulses with the pixel-reset gate on | The lead time is too short for the sensor to settle, or the lag time is shorter than the event delay of the sensor | Increase `:PIX:LEAD` and `:PIX:LAG`, or send `:PIX:GATE OFF` to compare |

## J12, External Sync Out

| Symptom | Likely cause | Fix |
|---|---|---|
| No pulses on J12 | The board is DISARMED (J12 pulses only while ARMED); J17 is unplugged or the charger does not give 15 V; or `:DIAG:HARD?` gives `"Sync Out off: …"` | Check J17 and the `12V OK` LED. Arm (open J11 first if the lasers must stay off). For `Sync Out off`, load the firmware again. |
| About 3.5 V on J12 into 50 Ω | No shunt on J21 | Fit J21: 1-2 for 50 Ω, 2-3 for Hi-Z |
| The J12 pulse is some nanoseconds earlier or later than the camera trigger | The J12 driver and the camera buffers have different delays | [Calibrate J12](SETUP.md#calibrate-j12) |
| `:OUTP:EXTS:STOR?` gives `0` | The flash holds no J12 offset (the board was not calibrated), or the offset in use is not stored (error 101) | Calibrate at 150 MHz (`:OUTP:EXTS:CAL?`) |
| `101,"Set-up not stored;…"` after `:OUTP:EXTS:OFFS` or `:OUTP:EXTS:CAL` | The clock jumper J20 is fitted (300 MHz): the firmware writes the flash only at 150 MHz | The offset is in use until power-off. To store it, remove the shunt from J20, restart and send the command again. |

If `:OUTP:EXTS:CAL?` gives a code that is not `0`, nothing was changed. Send `:SYST:ERR?` to read the
text:

| Error and text | Likely cause | Fix |
|---|---|---|
| `-221`, `DISARM first: …` | The board is ARMED or a laser start is pending | Send `DISARM` and then the command again |
| `-221`, and the reply has a measured value | The new offset does not fit with a very short period | Set a longer period or a shorter marker, and send the command again |
| `-241`, `no Sync Out pulse: 15 V supply missing?` | J17 is not connected, the charger does not give 15 V (`12V OK` LED dark), or the J12 driver has a fault | Connect the 15 V USB-C PD charger to J17, wait for the `12V OK` LED, and send the command again |
| `-241`, `no phase detector signal on GP26: …` | The camera supply +VCAM is off | Measure `VCAM` (TP8): it must be 1.8 V, or 3.3 V with J22 fitted |
| `-340`, `out of range: …` | The time from the camera trigger to J12 is more than 6 steps (40 ns at 150 MHz, 20 ns at 300 MHz) | Remove the shunt from J20 (150 MHz), restart and calibrate again. If the error stays, examine the J12 driver and the trigger buffer with a scope. |
| `-340`, `… not a V shape …` or `… top of the ADC range …` | The voltage of the phase detector on GP26 (`CAL_ADC`) is not correct: an open or shorted connection, a part fault, or noise | Send the command again. If the error stays, open J11, arm, and measure GP26 (Pico pin 31) with a meter: the voltage must be steady, between 0 V and +VCAM. Until the fault is repaired, set the offset by hand (`:OUTP:EXTS:OFFS`). |

## Wi-Fi

Read the state on the USB cable: the card *Network (Wi-Fi)* of the page, or `:SYST:COMM:WLAN:LINK?`.

| Symptom | Likely cause | Fix |
|---|---|---|
| `JOINING,"network not found"` | Wrong network name; the access point is off or out of range; or it is a 5 GHz-only network (the Pico 2 W radio uses 2.4 GHz) | Check the name (capitals matter) and the access point |
| `JOINING,"the network refused the passphrase"` | Wrong passphrase, or a network that needs a user name (WPA2-Enterprise, not supported) | Do the set-up again with the correct name and passphrase |
| `DHCP`, and it stays | The board joined, but the network gave no address | Check the DHCP server of the network. If the network accepts only known devices, give its administrator the address from `:SYST:COMM:WLAN:MAC?`. |
| `CONNECTED`, but the computer cannot connect | Wrong address or port, a firewall, or a network that isolates its clients | Use the address from `:SYST:COMM:WLAN:IPAD?` (port 4242 for scripts), from a computer on the same network |
| `FAULT,"…"` | The radio chip did not answer two tests in a row, and the board switched it off | Send `:SYST:COMM:WLAN ON` over USB. If it comes back often, note `:SYST:COMM:WLAN:RSSI?` and report it. |
| `OFF,"held off after a watchdog reset …"` | The board restarted itself, and the radio does not start again without a command | Read `:DIAG:RES:CAUS?` and `:DIAG:WATC:RES?`, then send `:SYST:COMM:WLAN ON` or power-cycle |
| `OFF,"the stored set-up cannot be read …"` | The stored record is damaged, or was written by firmware with other rules | Do the set-up again, or send `:SYST:COMM:WLAN:CLE` |
| `UNAVAILABLE`, or `-241,"Hardware missing;…"` after a Wi-Fi command | The `pico2` firmware image is loaded | Load the `pico2w` image on a Pico 2 W |
| The page does not let you change the Wi-Fi set-up, or `-203,"Command protected;…"` | You are connected over Wi-Fi: only the USB cable can change the set-up | Open `http://192.168.242.1/` on the USB cable, or use the serial port |
| `-200,"Execution error;DISARM first: …"` after a Wi-Fi command | The board is ARMED, or a laser start is pending | Send `DISARM`, then the Wi-Fi command again |
| `101,"Set-up not stored;flash is written only at the 150 MHz clock …"` | The clock jumper J20 is fitted | The set-up holds until power-off. To store it, remove the J20 shunt, power-cycle, and do the set-up again. |
| `:SYST:COMM:WLAN:SEC?` gives `NONE` for a network with a passphrase | `WLAN:SSID` was sent after `WLAN:PASS`, or without it: a new name discards the passphrase | Send `:SYST:COMM:WLAN:SSID`, then `:SYST:COMM:WLAN:PASS`, then `:SYST:COMM:WLAN ON` |
| `ERR busy: another host is connected` (port 4242) | Another connection has the link, or your own old connection was cut without a close | Close the other connection, or wait about 11 s |

## Restarts and firmware

| Symptom | Likely cause | Fix |
|---|---|---|
| `:DIAG:RES:CAUS?` gives `WATCHDOG` | The firmware stopped and the watchdog restarted it, DISARMED | Note what you were doing and report it. Arm again only after you know that it is safe. |
| `pio run -t upload` cannot find the Pico | The automatic restart into the bootloader failed | Unplug J17, then hold BOOTSEL while you connect the Pico's USB, and upload again or copy the UF2 |
| The first build fails on Windows with git path errors | The PlatformIO folder is on a long path | Keep it at the default `%USERPROFILE%\.platformio` |
