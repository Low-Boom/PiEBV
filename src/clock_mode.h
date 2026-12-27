#pragma once
// Boot-time clock choice from the DIP switch (board.h kPinClockSel).
//
//   DIP OFF: clk_sys stays at the SDK's 150 MHz, the RP2350's rated
//   speed: 6.667 ns per PIO cycle.
//   DIP ON: a pre-init hook (clock_mode.cpp) raises clk_sys to 300 MHz before
//   main(): 3.333 ns per PIO cycle. This is TWICE THE RATED SPEED. Soak-test each Pico
//   first (Hardware.md, "Clock switch").
//
// The pulse, SYNC and protocol code needs no change for 300 MHz: it all follows
// clock_get_hz(clk_sys), and DIAGnostic:CLOCk? and DIAGnostic:CLOCk:MODE? show it.
//
// The choice is made once per boot: changing the DIP switch takes effect at the next reset.
// After any watchdog timeout since the last power-up or RUN reset (DIAGnostic:WATChdog:RESets?
// counter, reset_scratch.h), the clock stays at 150 MHz even with the DIP switch ON, so
// an unstable chip cannot crash in a loop at 300 MHz. Power-cycle to try again.
//
// This header has no SDK dependency, so the simulator (tools/piebv_sim) prints the same
// DIAGnostic:CLOCk:MODE? text.

#include <cstdint>

constexpr uint32_t kStandardClockHz = 150000000;
constexpr uint32_t kOverclockHz = 300000000;

struct ClockModeInfo {
    bool jumperFitted;  // the DIP switch reads LOW at boot
    bool overclocked;   // clk_sys was raised to kOverclockHz
    const char *why;    // DIP switch ON but not overclocked: the reason; else nullptr
    uint32_t vregMv;    // core voltage setting as the hook left it, mV (DIAGnostic:VREG?, in volts)
};

// The state the pre-init hook left (all false / nullptr before it runs).
const ClockModeInfo &clockModeInfo();

// The reply text of DIAGnostic:CLOCk:MODE? (printed with a line end; the caller removes it):
//   STANDARD
//   OVERCLOCK (DIP switch ON)
//   STANDARD (DIP switch ON, overclock off: <why>)
// `Out` is anything with print(const char *) / println(const char *) (Arduino Print).
template <class Out>
void printClockMode(Out &out, const ClockModeInfo &m) {
    if (m.overclocked) {
        out.println("OVERCLOCK (DIP switch ON)");
    } else if (m.jumperFitted) {
        out.print("STANDARD (DIP switch ON, overclock off: ");
        out.print(m.why ? m.why : "unknown reason");
        out.println(")");
    } else {
        out.println("STANDARD");
    }
}
