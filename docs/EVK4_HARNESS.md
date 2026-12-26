# EVK4 camera harness

This page tells you how to build and test the cable that connects one camera port of the PiEBV board (J1–J6) to one Prophesee EVK4 HD camera. Build one harness for each camera.

> **No harness was built or tested yet.** The levels on this page come from a simulation. Read [Open items](#open-items) before you order parts, and measure the first harness.

![EVK4 harness wiring](img/evk4_harness.png)

## Settings on the board

| Item | Setting |
|---|---|
| J22 (camera signal level) | **Shunt fitted: 3.3 V.** At 1.8 V (J22 open) the level is too low for the EVK4 inputs. |
| D1 (white LED, `3V3`) | Lit |
| Cameras | **EVK4 only, on all six ports.** J22 sets the level of all six ports, and 3.3 V destroys the 1.8 V pins of an IDS camera. |
| Pixel-reset gate (`:PIX:GATE`) | Not used: the EVK4 has no pixel-reset input. |

Change J22 with the power off.

## Wiring

| J1–J6 pin (P1) | Board signal | Wire | EVK4 pin (P2) | EVK4 signal |
|---|---|---|---|---|
| 5 | `Syncn`, 1 MHz | pair 1, signal | 3 | SYNC_IN_P |
| 7 | GND | pair 1, return | 4 | SYNC_IN_N |
| 4 | `Triggern` | pair 2, signal | 5 | TRIG_IN_P |
| 2 | GND | pair 2, return | 6 | TRIG_IN_N |
| 3 | `TDRSTNn` | not connected | – | – |
| 1, 6, 8, 9, 10 | not connected on the board | not connected | – | – |
| – | – | not connected | 1, 2 | SYNC_OUT_P, SYNC_OUT_N |
| – | – | not connected | 7–10 | not used |

- **The harness has wires only. Do not add resistors:** the 47 Ω series resistors are on the board (R52–R57 for Sync, R58–R63 for Trigger).
- Each input of the camera is an opto-coupler with its own return wire. Do not connect the board ground to the camera ground.

## Parts for one harness

| Ref | Part | Quantity | Notes |
|---|---|---|---|
| P1 | 2 × 5 receptacle, 2.54 mm pitch, crimp or solder contacts | 1 | It must go into the shrouded box header J1–J6 (LCSC C5665). If the housing has no polarising key, mark pin 1 on it. Pin 1 of J1–J6 has the square pad and the triangle mark on the header. |
| P2 | Hirose ix Industrial plug, key B, 10 positions: `IX30G-B-10S-CV(7.0)` | 1 | The mating plug of the camera receptacle `IX80G-B-10P`. IDC termination, for AWG 26–28 only. The EVK4 manual also permits `IX31G-B-10S-CV(7.0)`, but that plug is for AWG 24–25: do not use it with W1. |
| W1 | Cable with 2 twisted pairs and an overall shield, AWG 26–28, wire insulation diameter 0.95–1.05 mm, cable outer diameter 6.3–7.2 mm | **2 m or less** | One pair for each signal with its return. Longer cables were not simulated. |
| – | Heat-shrink sleeving | as necessary | Over the cable end at P1. |

## Assembly

1. Cut the cable to length (2 m or less). Remove 40 mm of the jacket at the P1 end and the length
   that the Hirose assembly instruction gives at the P2 end.
2. P1 end: cut the shield back to the jacket and insulate it. Do not connect it to P1.
3. P1 end: terminate the four wires: pair 1 signal to pin 5, pair 1 return to pin 7,
   pair 2 signal to pin 4, pair 2 return to pin 2. Leave pins 1, 3, 6, 8, 9 and 10
   empty.
4. P2 end: terminate pair 1 signal to pin 3, pair 1 return to pin 4, pair 2 signal to pin 5 and
   pair 2 return to pin 6. Clamp the shield in the plug shell as the Hirose instruction shows.
   Leave pins 1, 2 and 7–10 empty.
5. Put a label on the harness: `EVK4 / 3V3 / J22 FITTED`.

## Test before you connect a camera

### Step 1: continuity

Use a multimeter, with the harness disconnected at both ends.

| Check | Result |
|---|---|
| P1.5 to P2.3 | less than 1 Ω |
| P1.4 to P2.5 | less than 1 Ω |
| P1.7 to P2.4, P1.2 to P2.6 | less than 1 Ω |
| P1.2 to P1.7 | open circuit (the two returns join only on the board) |
| Each of P2.3, P2.4, P2.5, P2.6 to the P2 shell | open circuit |
| P1.1, P1.3, P1.6, P1.8, P1.9, P1.10 to all other pins | open circuit |

### Step 2: signals

The camera trigger runs only while the board is ARMED. J11 keeps the lasers off in this test.

1. With the power off, disconnect all cameras and fit the shunt on J22.
2. **Open J11** (remove the shunt, or put it on 2-3). The lasers now stay off.
3. Connect P1 to one of J1–J6. Leave P2 free.
4. Connect the Pico's USB cable. D1 (`3V3`) must light.
5. Measure P2.3 against P2.4 with an oscilloscope: a 1 MHz square wave of 0 V to about 3.3 V. It runs also while DISARMED.
6. Send `:OUTP ON`. Measure P2.5 against P2.6: the marker pulse, 0 V to about 3.3 V (after a start: 2 µs wide, 1000 times a second).
7. Send `DISARM`. The marker pulse must stop.
8. Connect the camera. Keep J11 open until you want laser pulses.

### Step 3: first harness only

With the camera connected, measure P2.3 against P2.4:

- **High level:** it must be 2.5 V or more. If it is lower, R52–R63 on the board must have a lower value. The harness has no part to change.
- **Lowest level after a falling edge:** the simulation gives −0.91 V for a short time. The EVK4 manual gives no limit for a negative input voltage (see [Open items](#open-items)).

## Camera settings

- Set each EVK4 to sync **slave** mode. The board is the source of the 1 MHz clock.
- Set the marker width to 500 ns or more: that is the minimum trigger pulse that Prophesee specifies. The default is 2 µs (`:MARK:WIDT 2 US`).
- With `:OUTP:TRIG:SOUR CH1` the cameras get a copy of the Laser 1 pulse: the pulse width (`:PULS:WIDT`) must then be 500 ns or more. The firmware does not check it.
- The Trigger In circuit of the EVK4 inverts the signal (Metavision documentation). The rising (leading) edge of the trigger pulse gives the event of polarity 0, and the falling edge gives the event of polarity 1.

## Electrical data

| Parameter | EVK4 (manual) | PiEBV at the camera, J22 fitted (simulation, 0.5 m and 2 m) |
|---|---|---|
| Input high level, Sync In / Trigger In | 2.5 V to 5.5 V, 3.3 V typical | 2.83–3.11 V |
| Input low level | 0 V to 2 V | below 0.1 V |
| Input current when high | 2.7 mA; 5.4 mA at 3.3 V | 3.7–4.6 mA |
| Sync clock | 1 MHz pulse train (camera in slave mode) | 1 MHz, 50 % duty |
| Negative input voltage | not given | −0.91 V for a short time after a falling edge |

Source: [Prophesee EVK4 HD camera manual, Revision 1.1](https://prophesee.ai/wp-content/uploads/2023/01/EVK4-HD-Prophesee-Evaluation-Kit-Camera-Manual-1.1.pdf). Plug and cable sizes: the same manual, page 10, and the [Hirose ix Industrial cable list](https://www.hirose.com/en/product/campaign/pr/ix_industrial-applicable_cable_list).

## Open items

1. **Before you order: the negative input voltage.** Its limit is not published. Ask the camera supplier for the reverse voltage limit of the Sync In and Trigger In inputs, or measure the level on the first harness (step 3). If a limit makes it necessary, a small-signal Schottky diode across each input at the camera end (cathode to the P pin, anode to the N pin) keeps the level to approximately −0.3 V. This diode is not in the harness design.
2. **Longer cables.** Only 0.5 m and 2 m were simulated. Do not use a longer cable without a new simulation.

The reasons for the resistor value and the simulation tables are in the [design notes](design/SIGNALS.md#camera-line-series-resistors).
