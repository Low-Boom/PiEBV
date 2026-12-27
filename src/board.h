#pragma once
// GPIO assignments of the PiEBV 4-layer board. These MUST match
// "PiEBV_Pico.kicad_sch" (repo root). The Pico plugs into sockets
// J14/J15; J14 pad n = Pico physical pin n.
//
//   constant     GPIO   Pico pin   J14 pad   board net         drives
//   ----------   ----   --------   -------   ---------------   ---------------------------------
//   kPinExtSync  GP9       12         12     EXT_SYNC_GPIO     U19 -> J12 (External Sync Out); R77 4.7k to GND.
//                                                                pio1 SM0. Rev 3 board; not connected on Rev 2.
//   kPinTrigger  GP11      15         15     PWM_Trig          U5 -> U6 -> Trigger1..6; R9 4.7k to GND. The marker,
//                                                                or a copy of the CH1 pulse (OUTPut:TRIGger:SOURce).
//   kPinCh2      GP12      16         16     _PULSE_OUT_CH2    U8 -> U13 -> J8 (Laser 2); R18 4.7k to GND
//   kPinCh1      GP13      17         17     _PULSE_OUT_CH1    U7 -> U13 -> J7 (Laser 1); R17 4.7k to GND. No other load.
//   kPinSync     GP15      20         20     PWM_1MHz          U1 -> U2 -> Sync1..6, TP3. clk_gpout1, not PIO:
//                                                                only GP13/15/21 (23-25 internal) have a clock
//                                                                output, and GP13 is CH1 (sync_clock.h).
//   kPinPixGate  GP16      21    J15 pad 20 PIXRST_GATE       U3 pins 1+2 (NAND as inverter) -> U4 ->
//                                                                TDRSTN1..6; R24 10k to +3V3. Driven INVERTED
//                                                                (main.cpp): PIO latch high = pixels in reset.
//   kPinClockSel GP10      14         14     CLK_SEL           R29 1k -> J20.1 (J20.2 = GND). Clock switch, read once
//                                                                at boot (clock_mode.cpp): DIP ON = 300 MHz, DIP OFF = 150 MHz.
//                                                                Internal pull-up only; no capacitor on the net. R29
//                                                                limits the current if GP10 is driven with J20 DIP ON.
//   kPinArmedLed GP17      22    J15 pad 19 ARMED_LED         Q2 gate (R38 100k to GND) -> D3 "ARMED" (Rev 2 board). HIGH while
//                                                                ARMED. D3 lights only if J11 is closed and +12 V is good as
//                                                                well (LASER_EN -> D3 -> Q2 -> Q1). Status only: it gates nothing.
//   kPinCalAdc   GP26      31    J15 pad 10 CAL_ADC           Analog input (ADC0), Rev 4 board: the phase detector of the J12
//                                                                self-calibration (XOR of trigger line 6 and the J12 driver output,
//                                                                10k / 0.1 uF). The digital input buffer stays off (RP2350-E9).
//                                                                Not connected on a Rev 2 board. GP29 (ADC3) is not free: on a
//                                                                Pico 2 W the radio uses it.
//
// This table is the Rev 4 board. Neither Rev 3 nor Rev 4 has a trigger jumper (J10 and R19 of Rev 2 are
// removed): the firmware chooses what GP11 and GP9 carry. On a Rev 2 board GP9 is not
// connected, J12 is a hardware copy of the camera trigger line, and J10 must be on 2-3
// for GP11 to reach the cameras.
//
// CH1 is the HIGHER GPIO and CH2 the lower. The order is deliberate, so do not
// "tidy" these into ascending order.
// GP2-GP5 are not connected on this board. GP17 is not connected on the Rev 1 board (driving it there is harmless). GP10 (SYNC before it moved to the clock generator)
// is now the DIP-switch input.

#include <cstdint>

constexpr unsigned kPinExtSync = 9;
constexpr unsigned kPinTrigger = 11;
constexpr unsigned kPinCh2 = 12;
constexpr unsigned kPinCh1 = 13;
constexpr unsigned kPinSync = 15;
constexpr unsigned kPinPixGate = 16;
constexpr unsigned kPinClockSel = 10;
constexpr unsigned kPinArmedLed = 17;
constexpr unsigned kPinCalAdc = 26;

// J12 self-calibration (extsync_cal.h): the fixed difference between what the phase
// detector compares and what the connectors carry, in fs. It is added to the measured
// value: D at the connectors = D at the detector + this. The detector takes the camera
// trigger at the output of the buffer of line 6 and J12 at the output of its driver;
// the paths from there to the detector inputs and to the connectors are not equal.
// From the simulation of the board (tools/signal_sim/results_cal.md): typical value for
// J21 on 1-2, mean of +VCAM 1.8 V (3.60 ns) and 3.3 V (3.31 ns). Not measured on hardware.
constexpr int64_t kExtSyncCalBiasFs = 3460000;

constexpr unsigned kLaserPinMask = (1u << kPinCh1) | (1u << kPinCh2);
