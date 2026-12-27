# Safety

These are the safety rules of the PiEBV board, the most important first. Read them before you arm the
lasers for the first time. The set-up procedure is in [SETUP.md](SETUP.md), and the list of all pages
is in the [README](../README.md).

## Stop the lasers

- **Hardware stops: open J11 or unplug J17.** Take the J11 shunt off 1-2 (or press the E-stop switch
  that is wired there), or unplug the charger. Both work without the computer and the firmware.
- **`DISARM` stops the laser pulses as soon as the firmware reads it.** Click **DISARM** or press Esc
  on the control page, or type the six letters D-I-S-A-R-M in a terminal: in any case, anywhere in
  the input, on one line. Enter is not necessary if the terminal sends each key as you type it. A
  monitor with a separate input box, such as the Arduino IDE's, sends nothing until you press Enter.
  `:OUTP OFF`, `:ABOR` and `*RST` also disarm, at the end of their line.
- **A stop can cut a pulse short.** `DISARM`, a hardware stop, or a change of a pulse setting while
  ARMED can end the laser pulse that is in progress. Make sure that your driver tolerates a trigger
  pulse that is shorter than the set width.
- **A lost link does not disarm.** If the USB cable is pulled, the network fails, the computer goes to
  sleep, a script stops or the page is closed while ARMED, the board continues to run from J17 and
  the lasers continue to pulse. Use a hardware stop. If only the network failed, you can also send
  `DISARM` over USB.
- **`DISARM` can be late.** A host that reads its replies slowly, or not at all, can delay it by about
  0.6 s (about 1.2 s if the hosts of the USB link and of the network link are both slow). A radio
  chip that stops answering can add 1 s to 2 s, at most twice. After a wait of more than 3 s the
  watchdog restarts the board, DISARMED. These times are not measured on a board. The hardware stops
  have no such delay ([limits](CONNECTING.md#limits)).
- **Do not use a dark LED as proof that the lasers are off.** An LED can fail. To make the lasers safe,
  send `DISARM`, open J11 or unplug J17.

## Before you arm

- **The board always starts DISARMED,** after each power-up and each reset.
- **Three things must all be true** for a laser pulse: the firmware is ARMED, J11 is on 1-2 (or its
  E-stop switch is closed), and the 12 V driver supply is good (10.6 to 13.3 V, which needs the 15 V
  charger on J17). If one of them is not true, both laser outputs stay at 0 V.
- **`ARMED` on the page, or `1` from `:OUTP?`, shows only the firmware state.** The firmware cannot see
  J11 or the 12 V supply.
- **There is no password and no encryption.** Each computer that can reach the board on the network
  can arm the lasers, from the control page or over TCP port 4242. On the USB cable, each program on
  the computer can. Use Wi-Fi only on a network that you control. Wi-Fi is off until you set it up
  over USB.
- **The firmware sets no laser-driver limits.** Keep the pulse width, the duty and the spacing inside
  the ratings of your driver. In [combined mode](COMMANDS.md#combined-mode) (`:OUTP:COMB ON`) each
  driver gets two pulses in each period.
- **To run the cameras without the lasers, open J11 before you arm.** The camera trigger and J12 run
  only while ARMED, and J11 stops only the lasers. Do not close J11 again before you send `DISARM`.
- **After a restart by the watchdog, find the cause before you arm again.** `:DIAG:RES:CAUS?` then
  gives `WATCHDOG`. A script must ask the operator.

## Laser outputs and J12

- **Set the output mode before you connect equipment:** J18 for J7, J19 for J8, J21 for J12. Set the
  switch to 1-2 for a 50 Ω input or 2-3 for a high-impedance input. Verify the actuator with a meter
  and never leave it between positions. 50 Ω mode gives about 12 V into a high-impedance input, which
  can damage a 5 V logic input ([levels](SETUP.md#output-mode-j18-j19-j21)).
- **Do not use the output mode to keep a laser off.** J11 is the interlock.
- **One driver per output.** Never split an output with a BNC tee, and never join J7 and J8. To send
  both pulses to one light source or to two, use [combined mode](COMMANDS.md#combined-mode), still
  with one driver per output.
- **Do not short J12.**
- **The J12 calibration sends pulses while DISARMED.** For about 0.2 s, `:OUTP:EXTS:CAL?` puts pulses
  at 2.3 MHz on the camera trigger and on J12. Disconnect equipment on J12 that these pulses can
  damage or start.

## Cameras

- **3.3 V can destroy the inputs of an IDS camera.** Fit J22 only when no IDS camera is connected. J22
  sets the level of all six ports: do not use IDS and EVK4 cameras together.
- **Check the level each time before you connect an IDS camera.** The white LED `3V3` must be dark, and
  the test pad `VCAM` (TP8) must be at 1.8 V, measured with a meter.
- **Change J22 with the power off.**
- **Fit only wires 2, 3, 4, 5 and 7 in the IDS camera harness** (or cut wires 1, 6 and 8). Never join
  pin 1 or pin 8 to a ground wire: they are supplies of the camera (1.8 V and USB 5 V). Pin 6 is
  not documented: do not use it as a ground.
- **Set every camera to sync slave.** PiEBV drives the sync pin, and a camera that is sync master
  drives against it.
- **Seat the Pico before you connect a camera.** Without the Pico, the camera sync and reset lines are
  not defined.

## Board and power

- **Seat the Pico with its USB connector at the left edge.** The other way round can destroy it: the
  5 V supply of the board is then on one of its signal pins.
- **Do not fit a shunt on J23.** It is the fan header, and a shunt shorts the fan supply to ground.
- **Fan on J23:** one 12 V fan of 40 mm, 200 mA maximum, with the correct polarity (`+` = pin 1; the
  header has no key). Do not connect a fan to the 12 V supply of the laser drivers.

## Firmware, debugger and 300 MHz

- **Send `DISARM` before you load new firmware.** The upload restarts the Pico, and a restart during a
  pulse can make that pulse longer, by an estimated 35 to 80 ns.
- **Before you use a debugger (SWD), send `DISARM` and open J11** (or unplug J17). A debugger reset can
  hold a laser output high for milliseconds.
- **300 MHz (J20 DIP ON) is twice the rated speed of the chip.** Nothing detects a chip that runs but
  makes wrong timing. Do the [soak test](../Hardware.md#clock-switch-j20-300-mhz-overclock) with each
  Pico before you rely on it.
