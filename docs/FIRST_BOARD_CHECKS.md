# First-board checks

Do these checks on the first boards, before you connect a laser driver or a camera. The
circuit description is in the [hardware reference](../Hardware.md). The check numbers are
fixed: other pages refer to them.

Ordered by what would bite hardest.

1. **Bench-verify the laser outputs before connecting a laser driver.** With J17 on a 15 V PD
   charger, check +12V at C17 (11.54–12.05 V, typically 11.8 V) and that `LASER_PWR_OK` (U13 pins
   1/8) is high (~12 V). Fit J11 on 1-2 and J18/J19 on 1-2 (50 Ω mode), send `:OUTP ON`, then scope J7
   and J8 through a **50 Ω-terminated** input:
   - amplitude 0 V to 4.53–5.14 V (typically ~4.79 V); the budget rests on datasheet corners for
     U17's reference and U13's output resistance, so a measurement closes it;
   - CH2 rising exactly DELAY after CH1 (e.g. `:PULS:DOUB:DEL 10 US` → 10.000 µs,
     `:PULS:DOUB:DEL 13 NS` → 13.3 ns), and MARKER rising with every CH1 pulse for minutes at
     `:FREQ 3000`;
   - MARKER rising with every CH1 pulse at a FREQ whose period is not a whole number of cycles,
     e.g. `:FREQ 7000`;
   - the first pulse after `:OUTP ON` full width, and no two CH1 pulses closer than 1/FREQ while a
     host loops `:OUTP ON` / `DISARM` as fast as it can;
   - J7/J8 at 0 V after `DISARM`; after a reset (a power cycle of both J17 and the Pico USB, since
     neither the board nor the Pico 2 W has a reset button, and a watchdog timeout forced over SWD
     as described under [Boot and arming](design/FIRMWARE_HW.md#boot-and-arming)); and, while ARMED with pulses running,
     with J17 unplugged and while it is plugged back in;
   - Hi-Z mode: J18/J19 on 2-3 and the scope at 1 MΩ, 0 V to 4.55–5.08 V, with at most ~5 %
     overshoot (≤ ~5.3 V) at the far end of a 2 m cable (the source is ~49 Ω);
   - the shortest pulse: `:PULS:WIDT 20 NS` reaches full height at J7/J8 (U13's minimum input pulse is
     15 ns maximum for the current die, 25 ns for the older one; see [Amplitude budget](design/SIGNALS.md#amplitude-budget));
2. **Check the charger's PD behaviour.** The CH224A datasheet does not say what it does when the
   charger lacks the requested 15 V. The board is safe either way (U18 keeps the lasers disabled
   below ~11 V), but a small charger may leave them disabled. Measure VBUS_PD (C12) with the charger
   you will deploy. This also confirms that the CH224A completes the PD contract with DP/DM shorted
   at the chip (a connection carried over from the CH224K; WCH documents it only for the CH224K).
   If it does not, VBUS_PD stays at 5 V: lasers off, logic still running.
3. **Bench-confirm the camera I/O before plugging in six cameras.** First do check 7 (`+VCAM`).
   Then, with a fast probe and a short ground at the camera end of the harness, look at the
   overshoot of each edge. The series resistors (R52–R69, 47 Ω) are on the board, so this check
   is a measurement only: there is no resistor to fit. The simulation predicts a peak of 2.18 V
   and −0.34 V after a falling edge on a 1.8 V line
   ([Camera line series resistors](design/SIGNALS.md#camera-line-series-resistors)). Compare the measured values with what the camera
   allows.
   IDS documents the pins as 1.8 V
   but publishes no VIH/VIL, input pull or absolute maximum. With one camera, measure TDRSTN,
   Trigger and Sync at the camera end of the harness, and confirm pin 5 is not being driven by the
   camera (i.e. that it is configured as a sync slave).
4. **External Sync Out (J12), board Rev 3.** With J17 on the charger, J21 on 1-2 and
   `:OUTP:TRIG:SOUR MARK` (the default), scope J12
   through a **50 Ω-terminated** input: 0 V to 4.53–5.14 V, one pulse of MARKERWIDTH with every CH1
   period, also while DISARMED, and rising with the camera trigger lines.
   - **Measure the J12-to-camera offset** with `:OUTP:EXTS:OFFS 0`: J12 through the 50 Ω-terminated
     input, Trigger1 at J1 pin 4 with a 10× probe and a short ground spring, at the 50 % points of
     the rising edges (J12 ~2.4 V, Trigger1 0.9 V). Deskew the two scope channels first, and
     subtract the delay of J12's cable (RG-58 ~5.05 ns/m). Positive = J12 later.
   - The expected values of [External Sync Out](design/SIGNALS.md#external-sync-out-j12) are for the
     driver and buffer paths. This measurement also contains any fixed difference between the two
     PIO blocks (GP11 is on pio0, GP9 on pio1), which was not measured before: first confirm that
     the offset is the same after ten `:OUTP ON` / `DISARM` cycles and after a power cycle.
   - **Set the correction:** send `:SYST:ECHO ON`, then `:OUTP:EXTS:OFFS` with the measured value
     and the opposite sign, while DISARMED and at 150 MHz (clock jumper open). Send the value as
     you measured it, with its decimals: the firmware rounds it one time, to the nearest step.
     Example: J12 measured 11.4 ns late → `:OUTP:EXTS:OFFS -11.4 NS` (1.71 steps) →
     `OK :OUTP:EXTS:OFFS -1.333333333E-08 (-13.333 ns, -2 cyc, stored)`. The step is 6.667 ns
     (3.333 ns at 300 MHz) and the range is ±8 cycles. Measure again: the rest must be within
     half a step (here 11.4 − 13.333 = −1.9 ns: J12 is now 1.9 ns early). Record the set value, the
     rest (rising and falling edge) and the J21 setting in your notes for this board: the
     silkscreen has no field for them.
   - Power-cycle and check that `:OUTP:EXTS:OFFS?` gives the set value, and that `*RST` does not
     change it. `:DIAG:HARD?` must give `"OK"` and `:SYST:ERR?` must give `0,"No error"`.
   - **Flash sector of the offset (first board, Pico 2 W).** The offset and the Wi-Fi set-up are in
     different flash sectors. Store a Wi-Fi set-up (`:SYST:COMM:WLAN ON`), then set three
     different offsets, then power-cycle: the last offset and the Wi-Fi set-up must both be
     there (`:OUTP:EXTS:OFFS?`, `:SYST:COMM:WLAN:SSID?`, `:SYST:COMM:WLAN:SAV?` gives `1`). Store
     the Wi-Fi set-up again with another name and power-cycle: the offset must be the same.
     Then set an offset with the radio joined, and check that the link comes back
     (`:SYST:COMM:WLAN:LINK?`). These flash writes were checked only on a computer
     (`tools/cal_check`), not on a board.
   - These values are for `+VCAM` = 1.8 V. With J22 fitted (3.3 V) the camera buffers are faster
     and the camera edge is about 2.6 ns earlier (typical; `tools/signal_sim/rev3_sim.py`). Measure the
     offset again after a change of J22 or J21.
   - **CH1 copy.** Send `:OUTP:TRIG:SOUR CH1`: Trigger1 and J12 must be at 0 V while DISARMED.
     With J11 open, send `:OUTP ON`: both must carry one pulse of WIDTH with every period, with
     the same offset as before, and return to 0 V after `DISARM`. Send `:OUTP:TRIG:SOUR MARK`.
   - With J21 on 2-3 and the scope at 1 MΩ: 4.55–5.08 V, peak at most ~5.3 V at the end of a 2 m
     cable. With the Pico's USB alone (J17 unplugged), J12 must stay at 0 V. `:DIAG:HARD?` must
     give `"OK"`.
   - With `:PIX:GATE OFF`, TDRSTN at every camera port must stay high (no other source of pixel
     reset).
   - On a Rev 2 board GP9 is not connected: J12 is a hardware copy of the camera trigger line,
     `:OUTP:EXTS:OFFS` has no effect, and the measured offset is only written on the silkscreen.
5. **Before the first USB-C PD power-up, check the fine-pitch parts for solder bridges.** J17's pads are
   as little as 0.27 mm apart, U20's leads have 0.5 mm pitch (SOT-583) and U16's and U17's leads 0.65 mm pitch, on lead-free HASL. Look at U20 for bridges between adjacent pins (check 7 measures its function). With no power applied, check
   that VBUS_PD is not shorted to GND, CC1 or CC2 (at J17 and U14 pins), and that +5V_PD and +5V are
   not shorted to GND (at U16). U14's CC pins are rated to 32 V, but a VBUS-to-CC bridge would put
   VBUS_PD on the cable's CC line. U14 pins 1 (VHV) and 8 (VBUS) sit directly on VBUS_PD, so also
   check U14 pin 1 against pin 2 (GND) and pin 8 against pin 9 (CFG1, rated
   only 3.8 V). U17's IN (pins 1-3) and OUT (pins 11-12) are on opposite sides of the package and cannot
   bridge; check OUT against ADJ (pin 10): a bridge there sets +12V to about 0.6 V (U18 then
   holds the outputs off). Also confirm that J17's four shell legs are
   soldered (they are through-hole with no paste).

6. **Clock jumper J20:** with no shunt, `:DIAG:CLOC?;CLOC:MODE?` must give
   `150000000;"STANDARD"`; with a shunt, after a power-cycle, `300000000;"OVERCLOCK (jumper fitted)"`.
   Measure about 1 kΩ (R29) from J20.1 to Pico pin 14 (GP10) and continuity from J20.2 to GND,
   with no short between J20.1 and J20.2 when the shunt is off. Only if you use 300 MHz: do the soak
   test under
   [Clock jumper](../Hardware.md#clock-jumper-j20-300-mhz-overclock) for each Pico before you rely on it.

7. **Camera I/O level `+VCAM` (Rev 2), before any camera is connected.** With the Pico fitted and
   J22 **open**, measure TP8 (`VCAM`) with a meter: it must be 1.76–1.84 V, and D1 must be dark.
   TP7 (`1V8`) must be the same. TP6 (`3V3`) must be 3.2–3.4 V. Measure U20 pin 4 (PR1): it must
   be at the level of TP6 (R34 and R70 pull it up). Then fit J22: TP8 must go to TP6 less
   a few mV, D1 must light, PR1 must be about 0.55 V. Remove J22: TP8 must return to 1.8 V.
   If TP8 is not 1.8 V with J22 open,
   do not connect an IDS camera: check R34 and R70 (10 kΩ each, PR1 to +3V3) and U20 for solder bridges
   (0.5 mm pitch). Do this measurement again each time before you connect an IDS camera.
   Bench test of a failed U9 (the TPS2116 data sheet does not state this case): with J22 open
   and no camera connected, hold the U9 output (TP7) low and confirm that +VCAM (TP8) does not
   go to 3.3 V.
8. **Status LEDs (Rev 2).** With J17 on a 15 V charger, D2 (`12V OK`) must light when `LASER_PWR_OK`
   goes high, and stay dark on a 5 V-only supply. D3 (`ARMED`) must light only with all three of:
   `:OUTP ON` sent, J11 on 1-2, D2 lit. Check each one alone: `DISARM`, J11 on 2-3, J17 unplugged
   must each turn D3 off. With the outputs into 50 Ω: D4 and D5 must flash once for each pulse
   pair at `:FREQ 1` and be on continuously at `:FREQ 1000`, and be dark when DISARMED; D6 must
   follow the marker. Send `:PULS:WIDT 20 NS` and check that D4 and D5 still light. The levels at J7 and J8 (check 1)
   must be inside 4.53–5.14 V with the sense dividers fitted.
9. **EVK4 harness (Rev 2), if you use EVK4 cameras.** Do the continuity table and the powered
   check of [docs/EVK4_HARNESS.md](EVK4_HARNESS.md) before you connect a camera. With the
   camera connected, the level between SYNC_IN_P and SYNC_IN_N must be 2.5 V or more when high.
   The harness has no resistors: the series resistors are on the board (R52–R63).

10. **Cooling fan supply (U24, J23), if you use a fan.** The board is specified for one 12 V,
    40 mm fan. With J17 on a 15 V charger and no fan
    connected, measure J23 pin 1 (`+`) against pin 2: it must be 11.5–12.5 V. Then connect the
    fan (`+` = pin 1; the header has no key). Confirm that the fan starts at the lowest and the
    highest input (about 14.2 V and 15.75 V on VBUS_PD), cold and warm. A fan near the 200 mA
    limit can need more current to start than it draws when it runs; if it does not start, use
    a fan with a lower rated current. Feel or measure the temperature of U24 after 10 minutes
    with the fan running: the junction temperature was not measured in the design. Do not fit
    a shunt on J23: it shorts the fan supply to GND.

## Network checks

The network link ([Network (Wi-Fi)](CONNECTING.md#network-wi-fi)) was not tested on a board. Do
these checks with J11 open (no laser output), at 150 MHz first.

1. **Power-up time of the radio.** Send `:SYST:ECHO ON`, then `:SYST:COMM:WLAN:SSID "…"`,
   `:SYST:COMM:WLAN:PASS "…"` and `:SYST:COMM:WLAN ON` over USB. Measure the time to the
   `OK :SYST:COMM:WLAN 1 …` reply. The firmware allows 8 s for it (the watchdog period for this
   call). `:DIAG:RES:CAUS?` giving `WATCHDOG` after `WLAN ON` means that the radio start hung.
2. **Join.** `:SYST:COMM:WLAN:LINK?;IPAD?` gives `CONNECTED` and an address. Note the time from
   `WLAN ON`.
3. **Stored set-up.** Power-cycle. The board joins the network again without a command, and
   `:SYST:COMM:WLAN:SAV?` gives `1`. `:DIAG:WATC:RES?` stays 0. Then send `:SYST:COMM:WLAN OFF`
   and `:SYST:COMM:WLAN ON` three times: each `WLAN OFF` switches the radio chip off, and each
   `WLAN ON` must start it and join again.
4. **Commands over the network.** Connect to port 4242. `*IDN?`, the queries, a setting,
   `:OUTP ON` and `DISARM` give the same results as on USB. A second connection gets `ERR busy`.
   A connection that opens and closes at once (`nc -z <address> 4242`, ten times) changes
   nothing: `:DIAG:WATC:RES?` stays 0 and the next connection works. Restart the server after a
   second connection: connect a second host (it gets `ERR busy`), close both, then send
   `:SYST:COMM:WLAN OFF` and `:SYST:COMM:WLAN ON` over USB within a minute. The board must join
   and take a connection again.
5. **`DISARM` latency.** With a scope on Pico pin 17 (GP13, CH1; Rev 2: J10 pin 1), send `DISARM` over the network and over USB
   while the other link sends queries continuously (for example
   `:FREQ?;:PULS:WIDT?;DOUB:DEL?;:OUTP?;:DIAG:HARD?`). Measure the time from the command to the
   end of the pulses on each link. Then, while ARMED, send `DISARM` and close the connection
   without reading (the close then often resets it):
   `python3 -c "import socket; s=socket.create_connection(('<address>',4242)); s.sendall(b'DISARM\n'); s.close()"`.
   The board must disarm each time.
6. **Pulse timing with network traffic.** Repeat the timing checks (pulse width, CH1-to-CH2 delay,
   sync period) while a host sends queries continuously over the network. The values do not
   change.
7. **Lost network.** Switch the access point off while connected and ARMED (J11 open), with a host
   that polls queries over the network (the GUI does). `:SYST:COMM:WLAN:LINK?` over USB gives
   `JOINING,"link lost"` and later `JOINING,"network not found"`. Switch it on: the board joins
   again. During all of this, USB commands answer, `DISARM` over USB acts without a delay that
   you can see, and `:DIAG:WATC:RES?` stays 0. This is the check for a reply that the host no
   longer acknowledges.
8. **Lost host.** Disconnect the host computer from the network without closing the connection.
   Note the time until `:SYST:COMM:WLAN:CLI?` gives `""` (about 11 s for an idle connection).
9. **Wrong passphrase, unknown network.** `:SYST:COMM:WLAN:LINK?` gives `JOINING` with the reason,
   and USB commands answer. `FAULT` here is a firmware error: the test command to the radio must
   get its answer also from a radio that is not joined. After a `FAULT`, from any cause,
   `:SYST:COMM:WLAN ON` must start the radio again. Read `:SYST:COMM:WLAN:LINK?` for some hours of
   normal use at the place of use: a `FAULT` with a radio that is in order means that the test of
   the radio is too strict.
10. **300 MHz.** Fit the clock jumper and power-cycle. The stored set-up joins the network.
    `WLAN ON` with a new name gives error 101 (`Set-up not stored`), and `:SYST:COMM:WLAN:SAV?`
    gives `0`. This combination is outside the RP2350 specification and may not work on every
    Pico.
11. **Range.** Read `:SYST:COMM:WLAN:RSSI?` at the place of use. The In1 GND plane and the In2 +5V and
    +3V3 islands run under the whole module, including its antenna, and F.Cu and B.Cu carry GND
    fill and some tracks there; this copper shortens the radio's range. The board has no antenna
    keep-out.
12. **Interference.** Check the camera sync, trigger and pixel-reset lines and the laser outputs
    with a scope while the radio transmits (a host that sends queries continuously).
